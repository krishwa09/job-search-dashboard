"""Jooble - official partner search API. Free key on request, covers India.

Docs / key request: https://jooble.org/api/about
"""
from __future__ import annotations

import httpx
from sqlalchemy.orm import Session

from ..services import settings_store
from .base import JobProvider, ProviderError, RawJob, SearchQuery, parse_dt, strip_html

API = "https://jooble.org/api/{key}"


class JoobleProvider(JobProvider):
    key = "jooble"
    label = "Jooble"
    requires_credentials = False
    credential_keys = ["JOOBLE_API_KEY"]
    docs_url = "https://jooble.org/api/about"
    region_note = "Free API key by email. Aggregates Indian portals including many Naukri listings."

    def search(self, query: SearchQuery, db: Session) -> list[RawJob]:
        api_key = settings_store.get(db, "JOOBLE_API_KEY")
        if not api_key:
            raise ProviderError("Jooble API key not configured")

        jobs: list[RawJob] = []
        seen: set[str] = set()
        for keyword in query.keywords[:4]:
            body = {
                "keywords": keyword,
                "location": query.primary_location or "India",
                "page": "1",
            }
            try:
                with httpx.Client(timeout=30.0, follow_redirects=True) as client:
                    resp = client.post(
                        API.format(key=api_key),
                        json=body,
                        headers={"Content-Type": "application/json",
                                 "User-Agent": "job-search-dashboard/1.0"},
                    )
                if resp.status_code >= 400:
                    raise ProviderError(f"Jooble returned HTTP {resp.status_code}")
                data = resp.json()
            except ProviderError:
                raise
            except Exception as exc:
                raise ProviderError(f"Jooble request failed: {exc}") from exc

            for item in data.get("jobs", []) or []:
                ext = str(item.get("id") or item.get("link") or "")
                if ext in seen:
                    continue
                seen.add(ext)
                snippet = strip_html(item.get("snippet") or "")
                loc = item.get("location") or ""
                jobs.append(
                    RawJob(
                        source=self.key,
                        source_label=self.label,
                        external_id=ext,
                        title=(item.get("title") or "").strip(),
                        company=(item.get("company") or "").strip(),
                        location=loc,
                        is_remote="remote" in f"{loc} {snippet}".lower(),
                        description=snippet,
                        url=item.get("link") or "",
                        apply_url=item.get("link") or "",
                        salary_text=(item.get("salary") or "").strip(),
                        posted_at=parse_dt(item.get("updated")),
                        raw={"type": item.get("type"), "origin_source": item.get("source")},
                    )
                )
            if len(jobs) >= query.limit_per_provider:
                break
        return jobs[: query.limit_per_provider]
