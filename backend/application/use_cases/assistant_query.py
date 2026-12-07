"""Use case: assistant_query (§9.9, rule 32).

The LLM is ADVISORY ONLY: it returns a structured ProposedIntent and this
use case does nothing else — no repo writes, no driver calls. Execution
happens only if a human submits the proposal through submit_request.
"""

from __future__ import annotations

from dataclasses import dataclass

from backend.application.ports import LlmPort
from backend.domain.exceptions import ValidationError
from backend.domain.value_objects import ProposedIntent


@dataclass(frozen=True)
class AssistantQueryCommand:
    prompt: str
    tenant_id: str = "t1"


class AssistantQueryUseCase:
    def __init__(self, llm: LlmPort) -> None:
        self._llm = llm

    async def __call__(self, command: AssistantQueryCommand) -> ProposedIntent:
        if not command.prompt or not command.prompt.strip():
            raise ValidationError("prompt must be a non-empty string")
        return await self._llm.propose_intent(command.prompt.strip())
