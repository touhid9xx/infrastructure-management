"""Wi-Fi client boundary schemas (F9/F10 frontend contract)."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from backend.domain.entities import WiFiClient


class WiFiClientResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mac_address: str
    ip_address: str
    hostname: str
    connected_at: datetime
    signal_strength: int
    ap_id: UUID

    @classmethod
    def from_domain(cls, client: WiFiClient) -> WiFiClientResponse:
        return cls(
            mac_address=client.mac_address,
            ip_address=client.ip_address,
            hostname=client.hostname,
            connected_at=client.connected_at,
            signal_strength=client.signal_strength,
            ap_id=client.ap_id,
        )
