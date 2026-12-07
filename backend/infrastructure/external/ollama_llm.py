"""Ollama LLM adapter (LlmPort): structured intent proposals over HTTP.

Uses the stdlib HTTP client (no extra runtime dependency; LangChain's
create_agent is reserved for future multi-step workflows — single-step
structured extraction does not need it). temperature=0 for determinism
(rule 34); qwen2:1.5b on-path, qwen2:7b for deep-analysis prompts.
Any transport/parse failure surfaces as LlmUnavailableError (route -> 503).
Constructed ONLY in composition/container.py.
"""

from __future__ import annotations

import asyncio
import json
import urllib.request
from typing import Any

from backend.core.logging import get_logger
from backend.domain.exceptions import LlmUnavailableError
from backend.domain.value_objects import Capability, Intent, ProposedIntent

logger = get_logger(__name__)

_DEEP_KEYWORDS = ("root cause", "rca", "deep dive", "deep-dive", "analyse deeply", "analyze deeply")

_PROMPT_TEMPLATE = """You are an IT infrastructure planning assistant.
Propose ONE provisioning intent.

Respond with ONLY a JSON object with these keys:
- capability: one of "net", "compute", "san", "nas", "os"
- vendor: short vendor identifier, e.g. "cisco_ios", "libvirt", "netapp_ontap"
- action: short action identifier, e.g. "create_vlan"
- intent: object with action parameters (numbers/strings/booleans)
- rationale: one-sentence explanation

Operator request: {prompt}
"""


class OllamaLlmAdapter:
    def __init__(
        self,
        base_url: str,
        model_fast: str = "qwen2:1.5b",
        model_deep: str = "qwen2:7b",
        timeout_seconds: float = 120.0,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._model_fast = model_fast
        self._model_deep = model_deep
        self._timeout = timeout_seconds

    def select_model(self, prompt: str) -> str:
        lowered = prompt.lower()
        if any(keyword in lowered for keyword in _DEEP_KEYWORDS):
            return self._model_deep
        return self._model_fast

    async def propose_intent(self, prompt: str) -> ProposedIntent:
        model = self.select_model(prompt)
        payload = {
            "model": model,
            "prompt": _PROMPT_TEMPLATE.format(prompt=prompt),
            "stream": False,
            "format": "json",
            "keep_alive": "30m",
            "options": {"temperature": 0, "num_predict": 256},
        }
        try:
            body = await asyncio.to_thread(self._generate, payload)
        except Exception as exc:  # noqa: BLE001 - transport failure boundary
            raise LlmUnavailableError(f"ollama unavailable at {self._base_url}: {exc}") from exc
        return self._parse(body, model)

    def _generate(self, payload: dict[str, Any]) -> dict[str, Any]:
        request = urllib.request.Request(
            f"{self._base_url}/api/generate",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=self._timeout) as response:
            parsed: Any = json.loads(response.read().decode("utf-8"))
        if not isinstance(parsed, dict):
            raise LlmUnavailableError("ollama returned a non-object response")
        return parsed

    def _parse(self, body: dict[str, Any], model: str) -> ProposedIntent:
        content = body.get("response")
        if not isinstance(content, str) or not content.strip():
            raise LlmUnavailableError("ollama response missing structured content")
        try:
            proposal: Any = json.loads(content)
        except json.JSONDecodeError as exc:
            raise LlmUnavailableError(f"ollama returned invalid JSON: {exc}") from exc
        if not isinstance(proposal, dict):
            raise LlmUnavailableError("ollama proposal must be a JSON object")

        capability_raw = proposal.get("capability")
        vendor_raw = proposal.get("vendor")
        action_raw = proposal.get("action")
        intent_raw = proposal.get("intent", {})
        rationale_raw = proposal.get("rationale", "")
        try:
            capability = Capability(capability_raw)  # type: ignore[arg-type]
        except ValueError as exc:
            raise LlmUnavailableError(
                f"ollama proposed unknown capability: {capability_raw!r}"
            ) from exc
        if not isinstance(vendor_raw, str) or not vendor_raw.strip():
            raise LlmUnavailableError("ollama proposal missing vendor")
        if not isinstance(action_raw, str) or not action_raw.strip():
            raise LlmUnavailableError("ollama proposal missing action")
        if not isinstance(intent_raw, dict):
            raise LlmUnavailableError("ollama proposal intent must be an object")

        logger.info("llm_proposal model=%s vendor=%s action=%s", model, vendor_raw, action_raw)
        return ProposedIntent(
            capability=capability,
            vendor=vendor_raw.strip(),
            action=action_raw.strip(),
            intent=Intent.from_dict(intent_raw),
            rationale=rationale_raw.strip() if isinstance(rationale_raw, str) else "",
            model_version=model,
        )
