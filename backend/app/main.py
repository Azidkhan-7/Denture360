from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.database import Base, engine
import app.models  # noqa: F401
from app.routers import (
    admin,
    appointments,
    auth,
    caregivers,
    daily_positivity,
    doctors,
    hygiene,
    notifications,
    nutrition,
    patients,
    qr,
    reminders,
    rfid,
    videos,
    wellness,
)

settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Ensure schema exists for zero-setup Phase 1 SQLite runs;
    # production deployments should run `alembic upgrade head`.
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title=settings.APP_NAME,
    description=(
        f"{settings.APP_TAGLINE} — Shared FastAPI backend connecting the Flutter patient mobile app "
        "and the React Doctor / Caregiver / Admin web portals."
    ),
    version="1.0.0-phase1",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

prefix = settings.API_V1_PREFIX
app.include_router(auth.router, prefix=prefix)
app.include_router(patients.router, prefix=prefix)
app.include_router(doctors.router, prefix=prefix)
app.include_router(caregivers.router, prefix=prefix)
app.include_router(appointments.router, prefix=prefix)
app.include_router(hygiene.router, prefix=prefix)
app.include_router(reminders.router, prefix=prefix)
app.include_router(qr.router, prefix=prefix)
app.include_router(rfid.router, prefix=prefix)
app.include_router(videos.router, prefix=prefix)
app.include_router(daily_positivity.router, prefix=prefix)
app.include_router(nutrition.router, prefix=prefix)
app.include_router(wellness.router, prefix=prefix)
app.include_router(notifications.router, prefix=prefix)
app.include_router(admin.router, prefix=prefix)


@app.get("/")
def root():
    return {
        "name": settings.APP_NAME,
        "tagline": settings.APP_TAGLINE,
        "phase": "Phase 1 — Complete Software Prototype",
        "rfid_mode": settings.RFID_ADAPTER_MODE,
        "notification_provider": settings.NOTIFICATION_PROVIDER,
        "docs": "/docs",
    }


@app.get("/health")
def health():
    return {"status": "ok", "service": "denture-360-api"}
