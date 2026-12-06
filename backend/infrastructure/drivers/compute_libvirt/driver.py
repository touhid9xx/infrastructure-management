"""libvirt compute driver: Intent -> libvirt domain lifecycle calls.

Transport is injected (LibvirtPort): tests use a recording fake; the live
libvirt connection binds in the DOCKER-D lab stage (libvirt-python does not
install on native Windows — the worker/lab run in Docker anyway).
"""

from __future__ import annotations

import asyncio
from typing import Protocol
from xml.sax.saxutils import escape

from backend.core.logging import get_logger
from backend.domain.exceptions import ProvisioningError, ValidationError
from backend.domain.value_objects import Intent

logger = get_logger(__name__)


class LibvirtPort(Protocol):
    def define_vm(self, xml: str) -> str: ...

    def undefine_vm(self, name: str) -> None: ...

    def start_vm(self, name: str) -> None: ...

    def destroy_vm(self, name: str) -> None: ...

    def shutdown_vm(self, name: str) -> None: ...


def _require_name(intent: Intent) -> str:
    value = intent.get("name")
    if not isinstance(value, str) or not value.strip():
        raise ValidationError("intent.name must be a non-empty string")
    return value.strip()


def _positive_int(intent: Intent, key: str, default: int) -> int:
    value = intent.get(key, default)
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValidationError(f"intent.{key} must be a positive integer")
    return value


def build_domain_xml(name: str, vcpu: int, memory_mb: int) -> str:
    """Minimal KVM domain XML (deterministic for tests)."""
    safe_name = escape(name)
    return (
        "<domain type='kvm'>"
        f"<name>{safe_name}</name>"
        f"<vcpu>{vcpu}</vcpu>"
        f"<memory unit='MiB'>{memory_mb}</memory>"
        "<os><type>hvm</type></os>"
        "</domain>"
    )


class LibvirtDriver:
    def __init__(self, client: LibvirtPort) -> None:
        self._client = client

    async def apply(self, action: str, intent: Intent) -> str:
        try:
            if action == "create_vm":
                return await asyncio.to_thread(self._create_vm, intent)
            if action == "delete_vm":
                name = _require_name(intent)
                await asyncio.to_thread(self._delete_vm, name)
                return f"vm {name} deleted"
            if action == "start_vm":
                name = _require_name(intent)
                await asyncio.to_thread(self._client.start_vm, name)
                return f"vm {name} started"
            if action == "shutdown_vm":
                name = _require_name(intent)
                await asyncio.to_thread(self._client.shutdown_vm, name)
                return f"vm {name} shut down"
        except (ValidationError, ProvisioningError):
            raise
        except Exception as exc:  # noqa: BLE001 - vendor failure boundary
            raise ProvisioningError(f"libvirt {action} failed: {exc}") from exc
        raise ProvisioningError(f"libvirt driver does not support action {action!r}")

    def _create_vm(self, intent: Intent) -> str:
        name = _require_name(intent)
        vcpu = _positive_int(intent, "vcpu", default=1)
        memory_mb = _positive_int(intent, "memory_mb", default=512)
        xml = build_domain_xml(name, vcpu, memory_mb)
        vm_uuid = self._client.define_vm(xml)
        if intent.get("autostart", True) is not False:
            self._client.start_vm(name)
        logger.info("driver_apply vendor=libvirt action=create_vm vm=%s", name)
        return vm_uuid

    def _delete_vm(self, name: str) -> None:
        self._client.destroy_vm(name)
        self._client.undefine_vm(name)
