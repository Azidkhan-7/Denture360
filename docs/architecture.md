# Architecture & Security Overview

## System Architecture

```mermaid
flowchart LR
  Mobile["Flutter Patient App\n(Native Android Alarms & TTS)"] --> API["FastAPI REST API\n(/api/v1)"]
  Web["React + TypeScript Web\n(Doctor / Caregiver / Admin / 3D Studio)"] --> API
  ESP32["Phase 2: RFID Reader\n→ ESP32 Gateway"] -.->|"Swappable Adapter"| API
  API --> DB[("PostgreSQL 15+ / SQLite\nSQLAlchemy 2.0 + Alembic")]
  API --> Notif["Notification Adapter\n(Dev DB → FCM v1)"]
```

## Security Controls

- **Password Storage:** `bcrypt` salted hashing (cost 12); plaintext passwords are never logged or stored.
- **JWT + Refresh Rotation:** Short-lived access tokens (`HS256`, secret from env var) plus SHA-256 hashed refresh tokens stored in `refresh_tokens` for genuine server-side logout/revocation.
- **Zero-PHI QR Codes:** QR payloads encode only an opaque random identifier (`dcc:qr:<token>`). Authorization, revocation, expiry, and doctor verification status are verified server-side on every scan.
- **Strict RBAC:**
  - Patients access only their own records.
  - Doctors access only assigned patients or patients with an active authorized QR scan (last 24 hours).
  - Caregivers access only patients with an approved `caregiver_links` record (`patient_consent` or `legal_representative`).
  - Admin verifies doctors, manages accounts/CMS, and inspects immutable `audit_logs`.
- **Immutable Dental History:** Updates append snapshots to `patient_history` rather than overwriting clinical history.
