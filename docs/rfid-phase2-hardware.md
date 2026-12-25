# Phase 2 RFID Hardware Integration Guide

Denture Care Connect isolates all RFID communication behind `backend/app/adapters/rfid/base.py` (`RfidProviderAdapter`).

## Pipeline

```text
Food-safe encapsulated passive UHF/HF RFID tag (embedded in acrylic denture)
  → Stationary proximity RFID reader (e.g., Nightstand Soaking Case, Bathroom Shelf)
  → ESP32 / Hardware Gateway (HTTPS POST signed with shared secret)
  → FastAPI POST /api/v1/trackers/detections
  → PostgreSQL (rfid_devices, rfid_detections)
  → Mobile & Web Apps
```

## Switching from Phase 1 to Phase 2

1. Provision stationary readers and mount each at a named proximity zone (`RDR-NIGHTSTAND-01`, etc.).
2. Configure environment variables:
   ```env
   RFID_ADAPTER_MODE=esp32_http
   RFID_GATEWAY_SHARED_SECRET=<generate-strong-secret>
   ```
3. Implement HMAC request signature verification on the ESP32 ingestion endpoint.
4. No changes are required to database tables, React UI components, or Flutter screens.

## Accuracy & Honesty Note

RFID is strictly **proximity-based** (last station/zone that detected the passive tag). It does **not** report GPS latitude/longitude coordinates.
