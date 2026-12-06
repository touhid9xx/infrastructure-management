"""NetApp ONTAP block-storage driver: Intent -> ONTAP calls.

Transport is injected (NetAppPort): tests use a recording fake; the live
REST/client transport binds in the DOCKER-D lab stage.
"""

from __future__ import annotations

import asyncio
from typing import Protocol

from backend.core.logging import get_logger
from backend.domain.exceptions import ProvisioningError, ValidationError
from backend.domain.value_objects import Intent

logger = get_logger(__name__)


class NetAppPort(Protocol):
    def create_volume(self, name: str, size_gib: int, aggregate: str) -> str: ...

    def delete_volume(self, name: str) -> None: ...

    def create_lun(self, volume: str, name: str, os_type: str) -> str: ...


def _require_str(intent: Intent, key: str) -> str:
    value = intent.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"intent.{key} must be a non-empty string")
    return value.strip()


def _require_positive_int(intent: Intent, key: str) -> int:
    value = intent.get(key)
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValidationError(f"intent.{key} must be a positive integer")
    return value


class NetAppOntapDriver:
    def __init__(self, client: NetAppPort) -> None:
        self._client = client

    async def apply(self, action: str, intent: Intent) -> str:
        try:
            if action == "create_volume":
                name = _require_str(intent, "name")
                size_gib = _require_positive_int(intent, "size_gib")
                aggregate_raw = intent.get("aggregate", "aggr1")
                if not isinstance(aggregate_raw, str) or not aggregate_raw.strip():
                    raise ValidationError("intent.aggregate must be a non-empty string")
                aggregate = aggregate_raw.strip()
                result = await asyncio.to_thread(
                    self._client.create_volume, name, size_gib, aggregate
                )
                logger.info("driver_apply vendor=netapp_ontap action=create_volume name=%s", name)
                return result
            if action == "delete_volume":
                name = _require_str(intent, "name")
                await asyncio.to_thread(self._client.delete_volume, name)
                return f"volume {name} deleted"
            if action == "create_lun":
                volume = _require_str(intent, "volume")
                name = _require_str(intent, "name")
                os_raw = intent.get("os_type", "linux")
                if not isinstance(os_raw, str) or not os_raw.strip():
                    raise ValidationError("intent.os_type must be a non-empty string")
                result = await asyncio.to_thread(
                    self._client.create_lun, volume, name, os_raw.strip()
                )
                return result
        except (ValidationError, ProvisioningError):
            raise
        except Exception as exc:  # noqa: BLE001 - vendor failure boundary
            raise ProvisioningError(f"netapp_ontap {action} failed: {exc}") from exc
        raise ProvisioningError(f"netapp_ontap driver does not support action {action!r}")
