"""Assistant route (§9.9): POST /api/v1/assistant/query -> ProposedIntent.

Advisory only (rule 32): this never submits or executes anything. The
drawer UI turns a proposal into a normal submit_request call.
LlmUnavailableError maps to the 503 envelope via interfaces/errors.py.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends

from backend.application.ports import LlmPort
from backend.application.use_cases.assistant_query import (
    AssistantQueryCommand,
    AssistantQueryUseCase,
)
from backend.interfaces.deps import get_llm
from backend.interfaces.schemas.assistant import (
    AssistantQueryBody,
    AssistantQueryResponse,
    ProposedIntentResponse,
)

router = APIRouter(prefix="/api/v1", tags=["assistant"])


@router.post("/assistant/query", response_model=AssistantQueryResponse)
async def assistant_query(
    body: AssistantQueryBody,
    llm: LlmPort = Depends(get_llm),
) -> AssistantQueryResponse:
    proposal = await AssistantQueryUseCase(llm)(
        AssistantQueryCommand(prompt=body.prompt, tenant_id=body.tenant_id)
    )
    return AssistantQueryResponse(proposal=ProposedIntentResponse.from_domain(proposal))
