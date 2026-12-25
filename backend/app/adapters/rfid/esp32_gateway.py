"""Phase 2 ESP32 / Hardware Gateway RFID adapter contract.

Proposed hardware pipeline:
  Passive UHF/HF RFID Tag (food-safe encapsulated)
    -> Stationary Proximity RFID Reader (Nightstand Case / Bathroom Shelf / Kitchen)
    -> ESP32 / Hardware Gateway (HTTPS POST with HMAC/shared-secret header)
    -> FastAPI (/api/v1/trackers/detections)
    -> PostgreSQL -> Mobile & Web Applications

This adapter intentionally returns a clear configuration error in Phase 1
until physical readers and gateway credentials are provisioned.
"""

from __future__ import annotations

from app.adapters.rfid.base import (
    DetectionEventPayload,
    ReaderRegistrationPayload,
    RfidProviderAdapter,
    TagRegistrationPayload,
)
from app.config import get_settings


class Esp32GatewayRfidAdapter(RfidProviderAdapter):
    adapter_name = "esp32_http"
    is_simulated = False

    def _ensure_configured(self) -> None:
        if not get_settings().RFID_GATEWAY_SHARED_SECRET:
            raise RuntimeError(
                "Phase 2 ESP32 RFID gateway is not configured. Set RFID_GATEWAY_SHARED_SECRET "
                "or switch RFID_ADAPTER_MODE=simulated for Phase 1."
            )

    def register_tag(self, payload: TagRegistrationPayload) -> dict:
        self._ensure_configured()
        return {
            "accepted": True,
            "adapter": self.adapter_name,
            "is_simulated": False,
            "data_source": "ESP32_GATEWAY_PHASE2",
            "tag_uid": payload.tag_uid.upper(),
            "connection_status": "paired",
        }

    def register_reader(self, payload: ReaderRegistrationPayload) -> dict:
        self._ensure_configured()
        return {
            "accepted": True,
            "adapter": self.adapter_name,
            "is_simulated": False,
            "hardware_type": "ESP32_UHF_READER_PHASE2",
            "reader_code": payload.reader_code.upper(),
        }

    def ingest_detection(self, payload: DetectionEventPayload) -> dict:
        self._ensure_configured()
        return {
            "accepted": True,
            "adapter": self.adapter_name,
            "is_simulated": False,
            "data_source": "ESP32_GATEWAY_PHASE2",
            "reported_location": payload.reported_location,
            "signal_strength_rssi": payload.signal_strength_rssi,
            "proximity_zone": payload.proximity_zone,
            "alert_recommended": payload.proximity_zone == "out_of_range",
            "disclaimer": "Proximity reading from registered stationary RFID reader (not GPS).",
        }

    def build_status_meta(self) -> dict:
        configured = bool(get_settings().RFID_GATEWAY_SHARED_SECRET)
        return {
            "adapter": self.adapter_name,
            "is_simulated": False,
            "configured": configured,
            "label": "ESP32 Hardware Gateway (Phase 2)",
            "disclaimer": "Proximity-based reader detections only (not GPS).",
        }
