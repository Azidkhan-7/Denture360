"""Phase 1 simulated RFID adapter — strictly labeled as demo proximity data.

Important: RFID is proximity-based and never reports GPS coordinates.
"""

from __future__ import annotations

from app.adapters.rfid.base import (
    DetectionEventPayload,
    ReaderRegistrationPayload,
    RfidProviderAdapter,
    TagRegistrationPayload,
)


class SimulatedRfidAdapter(RfidProviderAdapter):
    adapter_name = "simulated"
    is_simulated = True

    def register_tag(self, payload: TagRegistrationPayload) -> dict:
        return {
            "accepted": True,
            "adapter": self.adapter_name,
            "is_simulated": True,
            "data_source": "SIMULATED_PHASE1",
            "tag_uid": payload.tag_uid.upper(),
            "connection_status": "connected",
            "notice": "Simulated RFID tag registered for Phase 1 demonstration only.",
        }

    def register_reader(self, payload: ReaderRegistrationPayload) -> dict:
        return {
            "accepted": True,
            "adapter": self.adapter_name,
            "is_simulated": True,
            "hardware_type": "SIMULATED_PHASE1_READER",
            "reader_code": payload.reader_code.upper(),
        }

    def ingest_detection(self, payload: DetectionEventPayload) -> dict:
        rssi = payload.signal_strength_rssi
        if rssi is None:
            rssi = -42 if payload.proximity_zone == "immediate" else -67 if payload.proximity_zone == "near" else -92
        return {
            "accepted": True,
            "adapter": self.adapter_name,
            "is_simulated": True,
            "data_source": "SIMULATED_PHASE1",
            "reported_location": payload.reported_location,
            "signal_strength_rssi": rssi,
            "proximity_zone": payload.proximity_zone,
            "alert_recommended": payload.proximity_zone == "out_of_range",
            "disclaimer": "Proximity detection only (not GPS). Simulated Phase 1 event.",
        }

    def build_status_meta(self) -> dict:
        return {
            "adapter": self.adapter_name,
            "is_simulated": True,
            "label": "Simulated Phase 1 Tracking",
            "disclaimer": "Demo proximity data only. Real RFID readers provide room/station proximity, not GPS.",
        }
