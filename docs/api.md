# REST API Reference

Base URL: `http://localhost:8000/api/v1` (interactive Swagger UI at `/docs`).

## Authentication
- `POST /auth/register` — Register patient, doctor (`license_number` required), or caregiver.
- `POST /auth/login` — Authenticate and receive JWT access token + rotating refresh token.
- `POST /auth/refresh` — Rotate refresh token for fresh credentials.
- `POST /auth/logout` — Revoke refresh token(s).
- `POST /auth/forgot-password` — Development-mode password reset request (non-enumerating).
- `GET /auth/me` — Current user summary + role profile ID.

## Patients & Dental Records
- `GET /patients/me` / `PUT /patients/me` — Own profile (updates append immutable `patient_history`).
- `GET /patients/me/dentures` / `POST /patients/me/dentures` / `PUT /patients/me/dentures/{id}`
- `GET /patients/{id}/history` / `POST /patients/{id}/history`
- `GET /patients/{id}/discomfort` / `POST /patients/{id}/discomfort`
- `GET /patients/{id}/documents` / `POST /patients/{id}/documents` / `GET /patients/{id}/documents/{doc_id}/download`
- `GET /patients/me/caregivers`

## Doctors
- `GET /doctors` — List doctors (`verified_only=true` for patient booking).
- `GET /doctors/{id}` — Doctor details & availability.
- `GET /doctors/{id}/slots?date=YYYY-MM-DD` — Live non-booked appointment slots.
- `POST /doctors/verify` — Admin verification endpoint.
- `GET /doctors/{id}/patients` — Assigned & QR-authorized patients.
- `GET /doctors/dashboard/summary` — Live analytics, today's schedule, 7-day hygiene trend.
- `POST /doctors/clinical-notes` — Save note + optional bedtime care instruction override.
- `PUT /doctors/discomfort/{log_id}/review`

## Appointments
- `POST /appointments` — Book slot (returns `409 Conflict` if double-booked).
- `GET /appointments`
- `PUT /appointments/{id}` — Confirm, reschedule, complete, add consultation notes / follow-up date.
- `DELETE /appointments/{id}` — Cancel appointment (frees slot cleanly).

## Hygiene & Activity
- `GET /tasks/today`
- `POST /tasks`
- `POST /tasks/{id}/complete` — Differentiates `completed`, `skipped`, `not_confirmed`, `not_recorded`.
- `GET /patients/{id}/activity?days=14`

## Bedtime Reminders
- `GET /sleep-schedule` / `POST /sleep-schedule` / `PUT /sleep-schedule`
- `GET /reminders`
- `POST /reminders/{id}/action` — `confirm`, `snooze`, `trigger`, `mark_unconfirmed` (notifies authorized caregiver gently).

## Secure QR Identification
- `GET /qr/my-token`
- `POST /qr/generate`
- `POST /qr/scan` — Verified doctors & admins only; supports documented `emergency_override`.
- `GET /qr/patient/{token}/activity`
- `POST /qr/revoke`
- `GET /qr/access-logs`

## Find My Denture (RFID)
- `GET /trackers` / `GET /trackers/readers` / `POST /trackers/readers`
- `POST /trackers/register`
- `POST /trackers/connect`
- `POST /trackers/detections`
- `GET /trackers/{id}/status`
- `GET /trackers/{id}/history`

## Wellness, Notifications & Admin
- `GET /education` (`category=3d_component` feeds the interactive 3D studio)
- `GET /positivity/today` / `POST /positivity/{id}/favorite` / `POST /positivity/mood`
- `GET /notifications` / `POST /notifications/{id}/read` / `POST /notifications/read-all`
- `GET /admin/overview`, `/admin/users`, `/admin/caregiver-links`, `/admin/content`, `/admin/audit-logs`, `POST /admin/assign-doctor`
