"""Read/write runtime settings.

Resolution order for any key:  database value  ->  environment value  ->  "".
This lets the Settings page add provider credentials without touching .env.
"""
from __future__ import annotations

import os

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import SECRET_SETTING_SUFFIXES
from ..models import AppSetting

_cache: dict[str, str] = {}
_cache_loaded = False


def load_all(db: Session) -> dict[str, str]:
    global _cache_loaded
    rows = db.execute(select(AppSetting)).scalars().all()
    _cache.clear()
    _cache.update({r.key: r.value for r in rows})
    _cache_loaded = True
    return dict(_cache)


def get(db: Session, key: str, default: str = "") -> str:
    if not _cache_loaded:
        load_all(db)
    val = _cache.get(key)
    if val:
        return val
    return os.getenv(key) or default


def set_many(db: Session, values: dict[str, str]) -> None:
    for key, value in values.items():
        row = db.get(AppSetting, key)
        if row is None:
            row = AppSetting(key=key, value=value or "")
            db.add(row)
        else:
            row.value = value or ""
    db.commit()
    load_all(db)


def invalidate() -> None:
    global _cache_loaded
    _cache_loaded = False
    _cache.clear()


def is_secret(key: str) -> bool:
    return key.endswith(SECRET_SETTING_SUFFIXES)


def mask(value: str) -> str:
    if not value:
        return ""
    if len(value) <= 6:
        return "*" * len(value)
    return f"{value[:3]}{'*' * 8}{value[-3:]}"
