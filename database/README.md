# Database Schema & Migrations

Denture Care Connect uses **SQLAlchemy 2.0** + **Alembic** migrations supporting both **PostgreSQL 15+** (production) and **SQLite 3** (zero-setup Phase 1 local prototype).

## Contents

- `schema.sql`: Complete PostgreSQL DDL covering all 22 core tables (`users`, `patients`, `doctors`, `caregivers`, `caregiver_links`, `dentures`, `patient_history`, `appointments`, `clinical_notes`, `care_tasks`, `task_logs`, `sleep_schedules`, `reminders`, `discomfort_logs`, `patient_qr_tokens`, `qr_access_logs`, `rfid_devices`, `rfid_readers`, `rfid_detections`, `notifications`, `educational_content`, `audit_logs`) plus supporting tables (`refresh_tokens`, `doctor_availability`, `patient_documents`, `positivity_messages`, `favorite_messages`, `mood_logs`).
- Live Alembic migrations live in `../backend/alembic/`.

## Running migrations

```powershell
cd backend
alembic upgrade head
python -m app.seed
```
