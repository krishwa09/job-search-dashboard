"""Runtime settings: provider credentials, AI key, discovery preferences."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..config import PROVIDER_KEYS, settings as app_settings
from ..database import get_db
from ..deps import get_current_user
from ..models import User
from ..providers import registry
from ..schemas import ProviderStatusOut, SettingsOut, SettingsUpdate
from ..services import ai, contacts as contacts_service, settings_store

router = APIRouter(prefix="/api/settings", tags=["settings"])

EXTRA_KEYS = ["ENABLED_PROVIDERS"]
EDITABLE = PROVIDER_KEYS + EXTRA_KEYS


def _build(db: Session) -> SettingsOut:
    values: dict[str, str] = {}
    secrets_set: dict[str, bool] = {}
    for key in EDITABLE:
        raw = settings_store.get(db, key)
        secrets_set[key] = bool(raw)
        values[key] = settings_store.mask(raw) if settings_store.is_secret(key) else raw

    providers = []
    for item in registry.statuses(db):
        provider = registry.get(item["key"])
        providers.append(
            ProviderStatusOut(
                **item,
                access_note=getattr(provider, "access_note", "") if provider else "",
            )
        )

    return SettingsOut(
        values=values,
        secrets_set=secrets_set,
        providers=providers,
        enrichment=contacts_service.enrichment_status(db),
        ai_enabled=ai.is_enabled(db),
        discovery_enabled=app_settings.discovery_enabled,
        discovery_time=f"{app_settings.discovery_cron_hour:02d}:{app_settings.discovery_cron_minute:02d}",
        database="PostgreSQL" if not app_settings.is_sqlite else "SQLite (local file)",
    )


@router.get("", response_model=SettingsOut)
def read_settings(
    _user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> SettingsOut:
    return _build(db)


@router.put("", response_model=SettingsOut)
def update_settings(
    payload: SettingsUpdate,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SettingsOut:
    unknown = [k for k in payload.values if k not in EDITABLE]
    if unknown:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, f"Unknown setting(s): {', '.join(unknown)}"
        )
    # A masked value coming back unchanged means "leave it alone".
    cleaned = {
        k: v for k, v in payload.values.items() if "*" * 6 not in (v or "")
    }
    settings_store.set_many(db, cleaned)
    return _build(db)


@router.get("/providers", response_model=list[ProviderStatusOut])
def provider_statuses(
    _user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> list[ProviderStatusOut]:
    out = []
    for item in registry.statuses(db):
        provider = registry.get(item["key"])
        out.append(
            ProviderStatusOut(**item, access_note=getattr(provider, "access_note", "") if provider else "")
        )
    return out
