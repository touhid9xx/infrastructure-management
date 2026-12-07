"""Capability model: the `Capability` enum (stored value on every node and
request) plus narrow structural protocols for capability sub-resources.

A node implements multiple capabilities by composition (rule 31): e.g. a NAS
that also runs VMs is both FileStorageCapable and ComputeCapable. Protocols
are @runtime_checkable attribute contracts for adapter-facing node views —
ManagedNode itself carries the capability *set*; sub-resource tuples are
populated by drivers when they enumerate a node (B5+).
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from backend.domain.entities import (
    BlockVolume,
    FileShare,
    Package,
    Service,
    Vlan,
    Vm,
    WiFiClient,
)
from backend.domain.value_objects import Capability

__all__ = [
    "BlockStorageCapable",
    "Capability",
    "ComputeCapable",
    "FileStorageCapable",
    "NetworkCapable",
    "OsCapable",
    "WiFiCapable",
]


@runtime_checkable
class NetworkCapable(Protocol):
    vlans: tuple[Vlan, ...]


@runtime_checkable
class ComputeCapable(Protocol):
    vms: tuple[Vm, ...]


@runtime_checkable
class BlockStorageCapable(Protocol):
    block_volumes: tuple[BlockVolume, ...]


@runtime_checkable
class FileStorageCapable(Protocol):
    file_shares: tuple[FileShare, ...]


@runtime_checkable
class OsCapable(Protocol):
    services: tuple[Service, ...]
    packages: tuple[Package, ...]


@runtime_checkable
class WiFiCapable(Protocol):
    """A node (access point) that can list currently associated clients."""

    def list_connected_clients(self) -> list[WiFiClient]: ...
