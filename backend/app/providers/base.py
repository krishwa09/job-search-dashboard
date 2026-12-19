"""Job provider contract shared by every source adapter."""
from __future__ import annotations

import html
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

TAG_RE = re.compile(r"<[^>]+>")
WS_RE = re.compile(r"[ \t]+")


def strip_html(value: str | None) -> str:
    if not value:
        return ""
    text = re.sub(r"<(br|/p|/div|/li|/h[1-6])\s*/?>", "\n", value, flags=re.I)
    text = re.sub(r"<li[^>]*>", "\n• ", text, flags=re.I)
    text = TAG_RE.sub(" ", text)
    text = html.unescape(text)
    text = WS_RE.sub(" ", text)
    text = re.sub(r"\n\s*\n\s*\n+", "\n\n", text)
    return text.strip()


def parse_dt(value) -> datetime | None:
    """Best-effort timestamp parsing across the formats providers use."""
    if value in (None, "", 0):
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if isinstance(value, (int, float)):
        try:
            seconds = float(value)
            if seconds > 1e11:  # milliseconds
                seconds /= 1000.0
            return datetime.fromtimestamp(seconds, tz=timezone.utc)
        except (OverflowError, OSError, ValueError):
            return None
    text = str(value).strip()
    if not text:
        return None

    # relative phrasings used by some boards ("3 days ago", "Just posted")
    rel = re.match(r"(?:posted\s*)?(\d+)\+?\s*(minute|hour|day|week|month)s?\s*ago", text, re.I)
    if rel:
        amount = int(rel.group(1))
        unit = rel.group(2).lower()
        delta = {
            "minute": timedelta(minutes=amount),
            "hour": timedelta(hours=amount),
            "day": timedelta(days=amount),
            "week": timedelta(weeks=amount),
            "month": timedelta(days=30 * amount),
        }[unit]
        return datetime.now(timezone.utc) - delta
    if re.search(r"just posted|today|new", text, re.I) and len(text) < 20:
        return datetime.now(timezone.utc)

    cleaned = text.replace("Z", "+00:00")
    for fmt in (None, "%Y-%m-%d %H:%M:%S", "%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y",
                "%d-%m-%Y", "%b %d, %Y", "%d %b %Y", "%Y/%m/%d"):
        try:
            dt = datetime.fromisoformat(cleaned) if fmt is None else datetime.strptime(text, fmt)
        except (ValueError, TypeError):
            continue
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    return None


@dataclass
class SearchQuery:
    """What to look for, derived from the user's profile."""

    keywords: list[str] = field(default_factory=list)
    skills: list[str] = field(default_factory=list)
    locations: list[str] = field(default_factory=list)
    experience_years: float = 0.0
    include_remote: bool = True
    max_days_old: int = 30
    limit_per_provider: int = 50

    @property
    def primary_keyword(self) -> str:
        return self.keywords[0] if self.keywords else "software engineer"

    @property
    def primary_location(self) -> str:
        return self.locations[0] if self.locations else ""


@dataclass
class RawJob:
    """A job as returned by a provider, before dedupe / scoring."""

    source: str
    source_label: str
    title: str
    company: str = ""
    location: str = ""
    is_remote: bool = False
    description: str = ""
    url: str = ""
    apply_url: str = ""
    external_id: str = ""
    salary_min: float | None = None
    salary_max: float | None = None
    salary_currency: str = ""
    salary_text: str = ""
    experience_min: float | None = None
    experience_max: float | None = None
    experience_text: str = ""
    posted_at: datetime | None = None
    source_updated_at: datetime | None = None
    company_domain: str = ""
    raw: dict = field(default_factory=dict)


class ProviderError(Exception):
    pass


class JobProvider:
    key: str = ""
    label: str = ""
    # True when the portal only grants access under a partner/employer agreement
    requires_credentials: bool = False
    credential_keys: list[str] = []
    docs_url: str = ""
    region_note: str = ""
    enabled_by_default: bool = True

    def configured(self, db: Session) -> bool:
        from ..services import settings_store

        if not self.credential_keys:
            return True
        return all(settings_store.get(db, k) for k in self.credential_keys)

    def missing_credentials(self, db: Session) -> list[str]:
        from ..services import settings_store

        return [k for k in self.credential_keys if not settings_store.get(db, k)]

    def status(self, db: Session) -> dict:
        configured = self.configured(db)
        return {
            "key": self.key,
            "label": self.label,
            "configured": configured,
            "requires_credentials": self.requires_credentials,
            "credential_keys": self.credential_keys,
            "missing_credentials": self.missing_credentials(db),
            "docs_url": self.docs_url,
            "region_note": self.region_note,
        }

    def search(self, query: SearchQuery, db: Session) -> list[RawJob]:  # pragma: no cover
        raise NotImplementedError
