"""Abstract RFID tracking adapter contract.

Phase 1 uses SimulatedRfidAdapter with clearly labeled demo records.
Phase 2 swaps in Esp32GatewayRfidAdapter (RFID Tag -> RFID Reader -> ESP32 -> FastAPI)
without changing tracking endpoints, database models, or frontend components.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from typing import Optional


@dataclass
class TagRegistrationPayload:
    tag_uid: str
    denture_id: str
    patient_id: str
    label: str


@dataclass
class ReaderRegistrationPayload:
    reader_code: str
    name: str
    location_label: str
    room_label: Optional[str] = None


@dataclass
class DetectionEventPayload:
    tag_uid: str
    reader_code: str
    reported_location: str
    signal_strength_rssi: Optional[int]
    proximity_zone: str  # immediate | near | out_of_range
    detected_at: datetime
    notes: Optional[str] = None


class RfidProviderAdapter(ABC):
    adapter_name: str
    is_simulated: bool

    @abstractmethod
    def register_tag(self, payload: TagRegistrationPayload) -> dict:
        raise NotImplementedError

    @abstractmethod
    def register_reader(self, payload: ReaderRegistrationPayload) -> dict:
        raise NotImplementedError

    @abstractmethod
    def ingest_detection(self, payload: DetectionEventPayload) -> dict:
        raise NotImplementedError

    @abstractmethod
    def build_status_meta(self) -> dict:
        raise NotImplementedError
