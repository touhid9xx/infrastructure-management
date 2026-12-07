"""Assistant boundary schemas (§9.9). Advisory only: the response carries
`advisory_only: true` by construction — there is no execute field."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from backend.domain.value_objects import Capability, ProposedIntent


class AssistantQueryBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    prompt: str = Field(min_length=1)
    tenant_id: str = "t1"


class ProposedIntentResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    capability: Capability
    vendor: str
    action: str
    intent: dict[str, Any]
    rationale: str
    model_version: str

    @classmethod
    def from_domain(cls, proposal: ProposedIntent) -> ProposedIntentResponse:
        return cls(
            capability=proposal.capability,
            vendor=proposal.vendor,
            action=proposal.action,
            intent=proposal.intent.as_dict(),
            rationale=proposal.rationale,
            model_version=proposal.model_version,
        )


class AssistantQueryResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    proposal: ProposedIntentResponse
    advisory_only: Literal[True] = True
