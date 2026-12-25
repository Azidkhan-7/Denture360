from app.adapters.rfid.base import (
    DetectionEventPayload,
    ReaderRegistrationPayload,
    RfidProviderAdapter,
    TagRegistrationPayload,
)
from app.adapters.rfid.esp32_gateway import Esp32GatewayRfidAdapter
from app.adapters.rfid.simulated import SimulatedRfidAdapter
from app.config import get_settings


def get_rfid_adapter() -> RfidProviderAdapter:
    mode = get_settings().RFID_ADAPTER_MODE.lower().strip()
    if mode == "esp32_http":
        return Esp32GatewayRfidAdapter()
    return SimulatedRfidAdapter()


__all__ = [
    "DetectionEventPayload",
    "ReaderRegistrationPayload",
    "RfidProviderAdapter",
    "TagRegistrationPayload",
    "SimulatedRfidAdapter",
    "Esp32GatewayRfidAdapter",
    "get_rfid_adapter",
]
