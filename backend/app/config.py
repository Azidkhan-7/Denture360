from functools import lru_cache
import secrets
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "Denture 360"
    APP_TAGLINE: str = "Care for your smile. Support for your journey."
    API_V1_PREFIX: str = "/api/v1"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True

    DATABASE_URL: str = "sqlite:///./denture_care_connect.db"

    JWT_SECRET_KEY: str = ""
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 14

    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"

    QR_DEFAULT_EXPIRY_DAYS: int = 180
    DEFAULT_BEDTIME: str = "22:00"
    DEFAULT_REMINDER_MINUTES_BEFORE: int = 30
    DEFAULT_CAREGIVER_ESCALATION_MINUTES: int = 45

    NOTIFICATION_PROVIDER: str = "dev"
    FCM_SERVER_KEY: str = ""
    FCM_PROJECT_ID: str = ""

    RFID_ADAPTER_MODE: str = "simulated"
    RFID_GATEWAY_SHARED_SECRET: str = ""

    # YouTube Data API v3 (backend only — never expose to frontend)
    YOUTUBE_API_KEY: str = ""
    YOUTUBE_CACHE_TTL_SECONDS: int = 3600
    YOUTUBE_SEARCH_DAILY_LIMIT: int = 60

    # Google Gemini API (Daily Positivity — backend only, NEVER expose to frontend)
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash-lite"
    GEMINI_CACHE_TTL_SECONDS: int = 14400
    GEMINI_DAILY_REFRESH_LIMIT: int = 20
    GEMINI_TIMEOUT_SECONDS: int = 10

    UPLOAD_DIR: str = str(Path(__file__).resolve().parent.parent / "uploads")

    def resolved_jwt_secret(self) -> str:
        if self.JWT_SECRET_KEY and "CHANGE_ME" not in self.JWT_SECRET_KEY:
            return self.JWT_SECRET_KEY
        if self.ENVIRONMENT.lower() == "production":
            raise RuntimeError("JWT_SECRET_KEY must be set via environment variable in production.")
        # Stable per-process dev fallback when .env is not configured yet
        return _DEV_SECRET

    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


_DEV_SECRET = secrets.token_urlsafe(48)


@lru_cache
def get_settings() -> Settings:
    return Settings()
