"""Cisco IOS-XE network driver: Intent -> CLI command mapping.

Transport is injected (CiscoCliPort): tests use a recording fake; the live
SSH transport binds in the DOCKER-D lab stage. String params are validated
against newline injection before they ever reach a command line.
"""

from __future__ import annotations

import asyncio
from typing import Protocol

from backend.core.logging import get_logger
from backend.domain.exceptions import ProvisioningError, ValidationError
from backend.domain.value_objects import Intent

logger = get_logger(__name__)


class CiscoCliPort(Protocol):
    def execute(self, commands: list[str]) -> str: ...


def _require_int(intent: Intent, key: str) -> int:
    value = intent.get(key)
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValidationError(f"intent.{key} must be an integer")
    return value


def _require_str(intent: Intent, key: str) -> str:
    value = intent.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"intent.{key} must be a non-empty string")
    if "\n" in value or "\r" in value:
        raise ValidationError(f"intent.{key} must not contain newlines")
    return value.strip()


def _optional_str(intent: Intent, key: str) -> str | None:
    value = intent.get(key)
    if value is None:
        return None
    if not isinstance(value, str) or "\n" in value or "\r" in value:
        raise ValidationError(f"intent.{key} must be a string without newlines")
    return value.strip() or None


class CiscoIosDriver:
    def __init__(self, client: CiscoCliPort) -> None:
        self._client = client

    async def apply(self, action: str, intent: Intent) -> str:
        commands = self._commands_for(action, intent)
        try:
            result = await asyncio.to_thread(self._client.execute, commands)
        except Exception as exc:  # noqa: BLE001 - vendor failure boundary
            raise ProvisioningError(f"cisco_ios {action} failed: {exc}") from exc
        logger.info("driver_apply vendor=cisco_ios action=%s", action)
        return result

    def _commands_for(self, action: str, intent: Intent) -> list[str]:
        if action == "create_vlan":
            vlan_id = _require_int(intent, "vlan_id")
            name = _optional_str(intent, "name")
            commands = ["configure terminal", f"vlan {vlan_id}"]
            if name is not None:
                commands.append(f"name {name}")
            commands.extend(["state active", "end", f"show vlan id {vlan_id}"])
            return commands
        if action == "delete_vlan":
            vlan_id = _require_int(intent, "vlan_id")
            return ["configure terminal", f"no vlan {vlan_id}", "end"]
        if action == "set_interface_description":
            interface = _require_str(intent, "interface")
            description = _require_str(intent, "description")
            return [
                "configure terminal",
                f"interface {interface}",
                f"description {description}",
                "end",
                f"show interfaces {interface} description",
            ]
        raise ProvisioningError(f"cisco_ios driver does not support action {action!r}")
