"""Driver registry (DriverRegistryPort): (capability, vendor) -> driver.

Routing is exact-match on the request's capability+vendor strings (B6
execute_request resolves through here). The default registry ships the
B5 drivers bound to UnavailableVendorClient: intent translation is real
and unit-tested with stub clients, but no live vendor transport exists
until the DOCKER-D lab — applying through the default registry fails
loudly (ProvisioningError) instead of pretending success.
"""

from __future__ import annotations

from backend.application.ports import VendorDriverPort
from backend.domain.exceptions import ProvisioningError, ResourceNotFoundError
from backend.domain.value_objects import Capability
from backend.infrastructure.drivers.compute_libvirt.driver import LibvirtDriver
from backend.infrastructure.drivers.net_cisco_ios.driver import CiscoIosDriver
from backend.infrastructure.drivers.san_netapp_ontap.driver import NetAppOntapDriver


class UnavailableVendorClient:
    """Placeholder transport for all B5 drivers (see module docstring)."""

    def __init__(self, capability: Capability, vendor: str) -> None:
        self._capability = capability
        self._vendor = vendor

    def _fail(self) -> None:
        raise ProvisioningError(
            f"no live transport for {self._capability.value}/{self._vendor}: "
            "vendor clients bind in the DOCKER-D lab stage"
        )

    # CiscoCliPort
    def execute(self, commands: list[str]) -> str:
        self._fail()
        return ""  # unreachable; _fail always raises

    # LibvirtPort
    def define_vm(self, xml: str) -> str:
        self._fail()
        return ""

    def undefine_vm(self, name: str) -> None:
        self._fail()

    def start_vm(self, name: str) -> None:
        self._fail()

    def destroy_vm(self, name: str) -> None:
        self._fail()

    def shutdown_vm(self, name: str) -> None:
        self._fail()

    # NetAppPort
    def create_volume(self, name: str, size_gib: int, aggregate: str) -> str:
        self._fail()
        return ""

    def delete_volume(self, name: str) -> None:
        self._fail()

    def create_lun(self, volume: str, name: str, os_type: str) -> str:
        self._fail()
        return ""


class SimulationVendorClient:
    """Canned-success simulator transport (settings.vendor_transport=simulation).

    Records nothing persistent; returns deterministic success strings so the
    execute pipeline can be demoed end-to-end before lab devices exist.
    Never used unless explicitly configured.
    """

    def __init__(self, vendor: str) -> None:
        self._vendor = vendor

    def execute(self, commands: list[str]) -> str:
        return f"SIMULATED {self._vendor} OK: {commands[-1] if commands else ''}"

    def define_vm(self, xml: str) -> str:
        name = "vm"
        marker = "<name>"
        if marker in xml:
            name = xml.split(marker, 1)[1].split("</name>", 1)[0]
        return f"sim-{name}"

    def undefine_vm(self, name: str) -> None:
        return None

    def start_vm(self, name: str) -> None:
        return None

    def destroy_vm(self, name: str) -> None:
        return None

    def shutdown_vm(self, name: str) -> None:
        return None

    def create_volume(self, name: str, size_gib: int, aggregate: str) -> str:
        return f"sim-{name}"

    def delete_volume(self, name: str) -> None:
        return None

    def create_lun(self, volume: str, name: str, os_type: str) -> str:
        return f"sim-lun-{name}"


class DriverRegistry:
    def __init__(
        self, drivers: dict[tuple[Capability, str], VendorDriverPort] | None = None
    ) -> None:
        self._drivers: dict[tuple[Capability, str], VendorDriverPort] = dict(drivers or {})

    def register(self, capability: Capability, vendor: str, driver: VendorDriverPort) -> None:
        key = (capability, vendor)
        if key in self._drivers:
            raise ProvisioningError(f"driver already registered for {capability.value}/{vendor}")
        self._drivers[key] = driver

    def resolve(self, capability: Capability, vendor: str) -> VendorDriverPort:
        try:
            return self._drivers[(capability, vendor)]
        except KeyError:
            raise ResourceNotFoundError(
                f"no driver registered for capability={capability.value} vendor={vendor}"
            ) from None

    def has(self, capability: Capability, vendor: str) -> bool:
        return (capability, vendor) in self._drivers

    def vendors_for(self, capability: Capability) -> list[str]:
        return sorted(vendor for cap, vendor in self._drivers if cap == capability)


def build_default_registry(transport: str = "unavailable") -> DriverRegistry:
    if transport not in ("unavailable", "simulation"):
        raise ValueError(f"unknown vendor_transport: {transport!r}")

    def client(
        capability: Capability, vendor: str
    ) -> UnavailableVendorClient | SimulationVendorClient:
        if transport == "simulation":
            return SimulationVendorClient(vendor)
        return UnavailableVendorClient(capability, vendor)

    registry = DriverRegistry()
    registry.register(
        Capability.NETWORK,
        "cisco_ios",
        CiscoIosDriver(client(Capability.NETWORK, "cisco_ios")),
    )
    registry.register(
        Capability.COMPUTE,
        "libvirt",
        LibvirtDriver(client(Capability.COMPUTE, "libvirt")),
    )
    registry.register(
        Capability.BLOCK_STORAGE,
        "netapp_ontap",
        NetAppOntapDriver(client(Capability.BLOCK_STORAGE, "netapp_ontap")),
    )
    return registry


__all__ = [
    "DriverRegistry",
    "SimulationVendorClient",
    "UnavailableVendorClient",
    "build_default_registry",
]
