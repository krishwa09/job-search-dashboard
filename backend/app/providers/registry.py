"""Provider registry."""
from __future__ import annotations

from sqlalchemy.orm import Session

from .adzuna import AdzunaProvider
from .base import JobProvider
from .jooble import JoobleProvider
from .partner import (
    FounditProvider,
    IndeedProvider,
    InstahyreProvider,
    LinkedInProvider,
    NaukriProvider,
)
from .public_boards import (
    ArbeitnowProvider,
    JobicyProvider,
    RemotiveProvider,
    TheMuseProvider,
)

PROVIDERS: list[JobProvider] = [
    AdzunaProvider(),
    JoobleProvider(),
    NaukriProvider(),
    FounditProvider(),
    InstahyreProvider(),
    IndeedProvider(),
    LinkedInProvider(),
    RemotiveProvider(),
    ArbeitnowProvider(),
    JobicyProvider(),
    TheMuseProvider(),
]

BY_KEY: dict[str, JobProvider] = {p.key: p for p in PROVIDERS}


def get(key: str) -> JobProvider | None:
    return BY_KEY.get(key)


def enabled_keys(db: Session) -> list[str]:
    """Which providers should run. Defaults to every configured provider."""
    from ..services import settings_store

    raw = settings_store.get(db, "ENABLED_PROVIDERS")
    if raw:
        wanted = {k.strip() for k in raw.split(",") if k.strip()}
        return [p.key for p in PROVIDERS if p.key in wanted]
    return [p.key for p in PROVIDERS if p.configured(db) and p.enabled_by_default]


def statuses(db: Session) -> list[dict]:
    enabled = set(enabled_keys(db))
    out = []
    for p in PROVIDERS:
        data = p.status(db)
        data["enabled"] = p.key in enabled
        out.append(data)
    return out
