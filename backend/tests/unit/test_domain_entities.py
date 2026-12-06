"""Domain entities + value objects: state machine, validation, Intent copying."""

from __future__ import annotations

from typing import Any

import pytest

from backend.domain.entities import ProvisioningRequest
from backend.domain.exceptions import ValidationError
from backend.domain.value_objects import (
    Capability,
    Intent,
    RelationshipType,
    RequestState,
    ResourceId,
    TenantId,
)


def _request() -> ProvisioningRequest:
    return ProvisioningRequest.create(
        tenant_id=TenantId("t1"),
        requester="alice@example.com",
        capability=Capability.BLOCK_STORAGE,
        vendor="netapp_ontap",
        action="create_volume",
        intent=Intent.from_dict({"size_gib": 100}),
        idempotency_key="vol-0001",
    )


def test_request_starts_pending_approval() -> None:
    request = _request()
    assert request.state is RequestState.PENDING_APPROVAL
    assert request.created_at == request.updated_at


def test_request_legal_transition_chain() -> None:
    request = _request()
    request.transition_to(RequestState.APPROVING)
    request.transition_to(RequestState.PROVISIONING)
    request.transition_to(RequestState.COMPLETED)
    assert request.state is RequestState.COMPLETED


def test_request_rejection_path() -> None:
    request = _request()
    request.transition_to(RequestState.REJECTED)
    assert request.state is RequestState.REJECTED


def test_request_illegal_transition_raises() -> None:
    request = _request()
    with pytest.raises(ValidationError):
        request.transition_to(RequestState.COMPLETED)
    with pytest.raises(ValidationError):
        request.transition_to(RequestState.PROVISIONING)


def test_terminal_state_has_no_exits() -> None:
    request = _request()
    request.transition_to(RequestState.APPROVING)
    request.transition_to(RequestState.PROVISIONING)
    request.transition_to(RequestState.FAILED)
    with pytest.raises(ValidationError):
        request.transition_to(RequestState.COMPLETED)


def test_tenant_id_rejects_blank() -> None:
    with pytest.raises(ValidationError):
        TenantId(" ")
    with pytest.raises(ValidationError):
        TenantId(" t1")


def test_resource_id_parse_roundtrip_and_invalid() -> None:
    created = ResourceId.create()
    parsed = ResourceId.parse(str(created))
    assert parsed == created
    with pytest.raises(ValidationError):
        ResourceId.parse("not-a-uuid")


def test_intent_is_defensively_copied() -> None:
    source: dict[str, Any] = {"vlan_id": 42, "nested": {"a": 1}}
    intent = Intent.from_dict(source)
    source["vlan_id"] = 7
    source["nested"]["a"] = 99
    assert intent.as_dict() == {"vlan_id": 42, "nested": {"a": 1}}

    exported = intent.as_dict()
    exported["nested"]["a"] = 5
    assert intent.get("vlan_id") == 42


def test_intent_rejects_blank_keys() -> None:
    with pytest.raises(ValidationError):
        Intent.from_dict({"": 1})


def test_relationship_type_values() -> None:
    assert [rel.value for rel in RelationshipType] == [
        "uplink",
        "hosts",
        "exports",
        "maps",
        "runs_on",
    ]
