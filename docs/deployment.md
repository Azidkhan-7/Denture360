# Deployment Guide — Denture 360 (Split Hosting)

This repository is configured for **Option 1 split hosting**:
- **Frontend (`web/`):** Vercel
- **Backend (`backend/`):** Render (Blueprint included via `render.yaml`) or Railway + PostgreSQL

> SQLite (`denture_care_connect.db`) is for local Phase 1 development only. Production uses PostgreSQL (`DATABASE_URL` is automatically normalized from `postgres://` or `postgresql://` to `postgresql+psycopg://` in `backend/app/database.py`).

## Step 1 — Deploy the Backend & PostgreSQL (Render)

1. Go to [Render](https://dashboard.render.com/) → **New → Blueprint**.
2. Connect `https://github.com/Azidkhan-7/Denture360`.
3. Render reads [`render.yaml`](../render.yaml) and provisions:
   - **`denture360-db`** (PostgreSQL)
   - **`denture360-api`** (FastAPI service running `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`)
4. Copy the live backend URL (for example `https://denture360-api.onrender.com`).
5. *(Optional — Phase 1 demo accounts)* Open the service **Shell** in Render and run once:
   ```bash
   python -m app.seed
   ```
   This seeds the clearly labeled sample accounts (`DemoCare#2026`).

*(Using Railway instead? Point the service root directory to `backend`, attach a PostgreSQL plugin, set `ENVIRONMENT=production`, `DEBUG=false`, `JWT_SECRET_KEY`, and `CORS_ORIGINS`; Railway can build directly from `backend/Dockerfile`.)*

## Step 2 — Deploy the Frontend (Vercel)

1. Go to [Vercel](https://vercel.com/new) → **Import Git Repository** → select `Azidkhan-7/Denture360`.
2. Configure the project:
   - **Root Directory:** `web`
   - **Framework Preset:** `Vite` (also set in `web/vercel.json`)
   - **Build Command:** `npm run build`
   - **Output Directory:** `dist`
3. Add the environment variable:
   - `VITE_API_BASE_URL` = `https://<your-backend-host>/api/v1` (must include `/api/v1`, no trailing slash)
4. Click **Deploy** and copy your live Vercel URL (for example `https://denture360.vercel.app`).

## Step 3 — Allow Vercel Origin on the Backend (CORS)

1. In Render (or Railway), update **`CORS_ORIGINS`** on `denture360-api` to your live Vercel URL (no trailing slash):
   ```text
   https://<your-app>.vercel.app
   ```
   (For multiple origins, separate with commas.)
2. Trigger a redeploy / restart on the backend service.
3. Verify:
   - `https://<your-backend-host>/health` returns `{"status":"ok","service":"denture-360-api"}`
   - Opening `https://<your-app>.vercel.app` loads the Auth Landing Page and live 3D Denture Studio, and signing in succeeds with zero CORS errors.

## Honest Phase 1 Production Notes
- `RFID_ADAPTER_MODE=simulated` serves clearly labeled demo proximity-zone data until Phase 2 ESP32 hardware is connected.
- `NOTIFICATION_PROVIDER=dev` stores in-app development notifications until FCM/SMTP credentials are configured.
- Uploaded files stored on ephemeral container disk (`backend/uploads/`) reset on redeploy; attach a persistent disk or object storage (S3/R2) before enabling production document uploads.
