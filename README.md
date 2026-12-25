# Denture Care Connect

**"Care for your smile. Support for your journey."**

Denture Care Connect is a complete, connected Phase 1 healthcare management ecosystem for patients using **complete dentures** and **removable partial dentures (RPD)**—designed especially for elderly patients, patients living with Alzheimer's or memory difficulties, caregivers, dentists, and administrators.

## Repository Structure

```text
Denture 360/
├── backend/              # Shared Python FastAPI + SQLAlchemy 2.0 + Alembic backend
│   ├── app/
│   │   ├── adapters/     # Pluggable RFID (Phase 1 simulated / Phase 2 ESP32) & Notification adapters
│   │   ├── models/       # All 22 core normalized tables + supporting tables
│   │   ├── routers/      # REST API routers (/api/v1/...)
│   │   ├── schemas/      # Pydantic request/response schemas
│   │   ├── services/     # RBAC, audit logs, QR token security, bedtime math (EN/HI/MR)
│   │   ├── main.py
│   │   └── seed.py       # Clearly labeled sample seed data
│   ├── alembic/          # Database migration environment & initial migration
│   └── tests/            # End-to-end pytest integration suite
├── web/                  # React + TypeScript + Tailwind + React Three Fiber + Recharts
│   └── src/components/
│       ├── denture3d/    # Procedural PBR Complete Denture & RPD 3D Studio
│       ├── DoctorPortal.tsx
│       ├── CaregiverPortal.tsx
│       ├── AdminPortal.tsx
│       ├── PatientPortal.tsx
│       └── RfidTrackingPanel.tsx
├── mobile/               # Flutter patient mobile app (all 22 screens + native Android alarms)
│   ├── android/app/src/main/AndroidManifest.xml
│   └── lib/
├── database/             # PostgreSQL reference DDL (schema.sql)
├── docs/                 # Architecture, API, setup, testing, RFID Phase 2, Android alarm guides
├── docker-compose.yml    # Optional PostgreSQL 16 + FastAPI container setup
└── .env.example
```

## Quick Start (Local Phase 1)

### 1. Backend (FastAPI)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
alembic upgrade head
python -m app.seed
uvicorn app.main:app --reload --port 8000
```

Interactive OpenAPI documentation: `http://localhost:8000/docs`.

*(If PostgreSQL is not installed locally, `DATABASE_URL` defaults to SQLite `sqlite:///./denture_care_connect.db` cleanly. Set `DATABASE_URL=postgresql+psycopg://...` in `.env` or use `docker compose up` for PostgreSQL 16.)*

### 2. Web Portal (Doctor, Caregiver, Admin, Patient Companion + 3D Studio)

```powershell
cd web
npm install
npm run dev
```

Open `http://localhost:5173`. Vite proxies `/api` to `http://127.0.0.1:8000`.

### 3. Flutter Mobile App (Patient App)

```powershell
cd mobile
flutter pub get
flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8000/api/v1
```

## Sample Demo Accounts (Clearly Labeled Sample Data)

All sample accounts use password **`DemoCare#2026`** (seeded only for local Phase 1 demonstration):

| Role | Name | Email |
|---|---|---|
| Doctor (Verified) | Dr. Ananya Rao | `dr.ananya@denturecare.demo` |
| Doctor (Verified) | Dr. Vikram Mehta | `dr.vikram@denturecare.demo` |
| Doctor (Pending) | Dr. Priya Nair | `dr.priya@denturecare.demo` |
| Caregiver | Meera Deshmukh | `meera@denturecare.demo` |
| Patient (Memory Mode) | Ramesh Deshmukh | `ramesh@denturecare.demo` |
| Patient (RPD) | Sunita Kulkarni | `sunita@denturecare.demo` |
| Administrator | Kavita Joshi | `admin@denturecare.demo` |

## Important Honest Phase 1 Boundaries

- **RFID Tracking** is **simulated proximity-zone data** (`SIMULATED_PHASE1`). RFID is proximity-based and does **not** provide GPS location.
- **Notifications / Email Reset** use a clearly labeled development adapter (`in_app_dev`) until Firebase Cloud Messaging and SMTP credentials are provided.
- **3D Denture Studio** uses custom MIT-licensed procedural Three.js PBR anatomy (`web/src/components/denture3d/buildDentureGeometry.ts`) with a graceful WebGL fallback, so zero external unverified assets or CDN HDRIs are required.
- **Flutter SDK** is not installed in the authoring container; the mobile codebase is complete and ready for `flutter pub get && flutter run` on any workstation with Flutter 3.4+.
- **Clinical Disclaimer:** Educational content never diagnoses conditions or replaces professional dental care.
