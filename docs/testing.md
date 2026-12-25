# Setup & Testing Guide

## Verified in this Environment

- **Backend Integration Suite (`pytest`):**
  ```powershell
  cd backend
  python -m pytest -v
  ```
  Covers bedtime reminder math (15/30/45 min & midnight wrap), patient registration, RPD registration, doctor registration & admin verification, double-booking `409 Conflict` prevention, immutable clinical history, dentist instruction priority override, caregiver consent gating (`403` before approval / allowed after approval), unconfirmed reminder caregiver notification, opaque zero-PHI QR token generation/scan/revocation & unassigned doctor denial, simulated RFID registration/detection/out-of-range demo alerts, refresh token rotation, and logout revocation.
- **Web TypeScript & Vite Production Build:**
  ```powershell
  cd web
  npm run build
  ```

## Deployment Notes

- Run PostgreSQL 16 via `docker compose up -d postgres` and set `DATABASE_URL=postgresql+psycopg://...`.
- Generate a strong `JWT_SECRET_KEY` (minimum 32 random bytes) and set `ENVIRONMENT=production`.
- Execute `alembic upgrade head` on startup before running `uvicorn app.main:app --host 0.0.0.0 --port 8000`.
- Configure Firebase Cloud Messaging credentials in `.env` when swapping `DevNotificationAdapter` for production push delivery.
