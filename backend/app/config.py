"""Application configuration.

Values come from environment variables / a .env file. Provider credentials can
additionally be overridden at runtime from the Settings page (stored in the
app_setting table) - see app.services.settings_store.
"""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)
UPLOAD_DIR = DATA_DIR / "resumes"
UPLOAD_DIR.mkdir(exist_ok=True)


def _bool(value: str | None, default: bool = False) -> bool:
    if value is None or value == "":
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


class Settings:
    def __init__(self) -> None:
        self.database_url: str = (
            os.getenv("DATABASE_URL")
            or f"sqlite:///{DATA_DIR / 'jobportal.db'}"
        )
        self.secret_key: str = os.getenv("SECRET_KEY") or "dev-insecure-change-me"
        self.access_token_expire_minutes: int = int(
            os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES") or 60 * 24 * 7
        )
        self.cors_origins: list[str] = [
            o.strip()
            for o in (
                os.getenv("CORS_ORIGINS")
                or "http://localhost:5173,http://127.0.0.1:5173"
            ).split(",")
            if o.strip()
        ]

        # AI
        self.openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
        self.openai_base_url: str = (
            os.getenv("OPENAI_BASE_URL") or "https://api.openai.com/v1"
        ).rstrip("/")
        self.openai_model: str = os.getenv("OPENAI_MODEL") or "gpt-4o-mini"

        # Scheduler
        self.discovery_enabled: bool = _bool(os.getenv("DISCOVERY_ENABLED"), True)
        self.discovery_cron_hour: int = int(os.getenv("DISCOVERY_CRON_HOUR") or 7)
        self.discovery_cron_minute: int = int(os.getenv("DISCOVERY_CRON_MINUTE") or 30)

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()

# Keys that may be supplied either via env or via the Settings page.
# (env value acts as the default; a DB value overrides it)
PROVIDER_KEYS = [
    "JOB_LOCATION_POLICY",
    "ADZUNA_APP_ID",
    "ADZUNA_APP_KEY",
    "ADZUNA_COUNTRY",
    "JOOBLE_API_KEY",
    "THEMUSE_API_KEY",
    "NAUKRI_API_KEY",
    "NAUKRI_API_BASE",
    "FOUNDIT_API_KEY",
    "FOUNDIT_API_BASE",
    "INSTAHYRE_API_KEY",
    "INSTAHYRE_API_BASE",
    "INDEED_PUBLISHER_ID",
    "INDEED_API_BASE",
    "LINKEDIN_API_BASE",
    "LINKEDIN_CLIENT_ID",
    "LINKEDIN_CLIENT_SECRET",
    "LINKEDIN_ACCESS_TOKEN",
    "HUNTER_API_KEY",
    "PDL_API_KEY",
    "PROXYCURL_API_KEY",
    "OPENAI_API_KEY",
    "OPENAI_MODEL",
]

SECRET_SETTING_SUFFIXES = ("_KEY", "_SECRET", "_TOKEN", "_ID")
