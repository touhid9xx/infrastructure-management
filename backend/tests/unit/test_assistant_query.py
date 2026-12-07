"""assistant_query use case + Ollama adapter (stubbed HTTP transport)."""

from __future__ import annotations

import json
import urllib.request
from typing import Any, cast

import pytest

from backend.application.use_cases.assistant_query import (
    AssistantQueryCommand,
    AssistantQueryUseCase,
)
from backend.domain.exceptions import LlmUnavailableError, ValidationError
from backend.domain.value_objects import Capability
from backend.infrastructure.external.ollama_llm import OllamaLlmAdapter
from backend.tests.conftest import FakeLlm


async def test_assistant_query_returns_proposal_without_executing(fake_llm: FakeLlm) -> None:
    use_case = AssistantQueryUseCase(fake_llm)

    proposal = await use_case(AssistantQueryCommand(prompt="create a prod vlan 42"))

    assert proposal.capability is Capability.NETWORK
    assert proposal.vendor == "cisco_ios"
    assert proposal.action == "create_vlan"
    assert proposal.intent.as_dict() == {"vlan_id": 42}
    assert fake_llm.prompts == ["create a prod vlan 42"]


async def test_assistant_query_rejects_blank_prompt(fake_llm: FakeLlm) -> None:
    use_case = AssistantQueryUseCase(fake_llm)
    with pytest.raises(ValidationError):
        await use_case(AssistantQueryCommand(prompt="   "))
    assert fake_llm.prompts == []


class _FakeResponse:
    def __init__(self, body: dict[str, Any]) -> None:
        self._body = body

    def read(self) -> bytes:
        return json.dumps(self._body).encode("utf-8")

    def __enter__(self) -> _FakeResponse:
        return self

    def __exit__(self, *args: object) -> None:
        return None


def _stub_urlopen(
    monkeypatch: pytest.MonkeyPatch, body: dict[str, Any], captured: dict[str, Any]
) -> None:
    def fake_urlopen(request: urllib.request.Request, timeout: float = 0) -> _FakeResponse:
        captured["url"] = request.full_url
        raw: bytes = cast(bytes, request.data or b"")
        captured["payload"] = json.loads(raw.decode("utf-8"))
        captured["timeout"] = timeout
        return _FakeResponse(body)

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)


async def test_ollama_adapter_parses_structured_proposal(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, Any] = {}
    proposal_json = {
        "capability": "san",
        "vendor": "netapp_ontap",
        "action": "create_volume",
        "intent": {"name": "vol1", "size_gib": 100},
        "rationale": "Needs 100GiB for the new DB.",
    }
    _stub_urlopen(
        monkeypatch,
        {"model": "qwen2:1.5b", "response": json.dumps(proposal_json)},
        captured,
    )
    adapter = OllamaLlmAdapter("http://ollama:11434", timeout_seconds=5.0)

    proposal = await adapter.propose_intent("make a 100GiB volume")

    assert proposal.capability is Capability.BLOCK_STORAGE
    assert proposal.vendor == "netapp_ontap"
    assert proposal.intent.as_dict() == {"name": "vol1", "size_gib": 100}
    assert proposal.model_version == "qwen2:1.5b"
    assert captured["url"].endswith("/api/generate")
    assert captured["payload"]["options"]["temperature"] == 0
    assert captured["payload"]["format"] == "json"


async def test_ollama_adapter_selects_deep_model_for_rca() -> None:
    adapter = OllamaLlmAdapter("http://ollama:11434")
    assert adapter.select_model("summarise this alert") == "qwen2:1.5b"
    assert adapter.select_model("find the root cause of the outage") == "qwen2:7b"


async def test_ollama_adapter_unreachable_raises_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def boom(request: urllib.request.Request, timeout: float = 0) -> _FakeResponse:
        raise OSError("connection refused")

    monkeypatch.setattr(urllib.request, "urlopen", boom)
    adapter = OllamaLlmAdapter("http://ollama:11434")
    with pytest.raises(LlmUnavailableError, match="ollama unavailable"):
        await adapter.propose_intent("anything")


async def test_ollama_adapter_invalid_json_raises_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, Any] = {}
    _stub_urlopen(monkeypatch, {"response": "not-json"}, captured)
    adapter = OllamaLlmAdapter("http://ollama:11434")
    with pytest.raises(LlmUnavailableError):
        await adapter.propose_intent("anything")


async def test_ollama_adapter_unknown_capability_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, Any] = {}
    _stub_urlopen(
        monkeypatch,
        {
            "response": json.dumps(
                {"capability": "warp", "vendor": "x", "action": "jump", "intent": {}}
            )
        },
        captured,
    )
    adapter = OllamaLlmAdapter("http://ollama:11434")
    with pytest.raises(LlmUnavailableError, match="unknown capability"):
        await adapter.propose_intent("anything")
