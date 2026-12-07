"""Domain exception hierarchy. Mapped to the HTTP error envelope in
backend/interfaces/errors.py. Entities/value objects land in B2; the base
hierarchy lands here so B1's error mapping has real types to map.
"""

from __future__ import annotations


class DomainError(Exception):
    """Base domain error. `code` = envelope code, `status_code` = HTTP status."""

    code: str = "domain_error"
    status_code: int = 400

    def __init__(self, message: str = "Domain error") -> None:
        super().__init__(message)
        self.message = message


class ValidationError(DomainError):
    code = "validation_error"
    status_code = 422


class PolicyViolationError(DomainError):
    """RBAC/quota/approval-policy refusal (e.g. approver == requester)."""

    code = "policy_violation"
    status_code = 403


class ResourceNotFoundError(DomainError):
    code = "not_found"
    status_code = 404


class ProvisioningError(DomainError):
    code = "provisioning_error"
    status_code = 502


class DriftError(DomainError):
    code = "drift_error"
    status_code = 409


class EventStreamError(DomainError):
    code = "event_stream_error"
    status_code = 502


class LlmUnavailableError(DomainError):
    """Advisory LLM unreachable/misconfigured — route degrades to 503."""

    code = "llm_unavailable"
    status_code = 503
