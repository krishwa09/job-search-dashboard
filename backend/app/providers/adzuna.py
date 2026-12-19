"""Adzuna - official public job search API. Free tier, strong India coverage.

Docs / free key: https://developer.adzuna.com/
"""
from __future__ import annotations

import logging

import httpx
from sqlalchemy.orm import Session

from ..services import settings_store
from .base import JobProvider, ProviderError, RawJob, SearchQuery, parse_dt, strip_html

log = logging.getLogger(__name__)
API = "https://api.adzuna.com/v1/api/jobs/{country}/search/{page}"


class AdzunaProvider(JobProvider):
    key = "adzuna"
    label = "Adzuna"
    requires_credentials = False
    credential_keys = ["ADZUNA_APP_ID", "ADZUNA_APP_KEY"]
    docs_url = "https://developer.adzuna.com/"
    region_note = "Free API key. Aggregates Indian job boards; set ADZUNA_COUNTRY=in."

    def search(self, query: SearchQuery, db: Session) -> list[RawJob]:
        app_id = settings_store.get(db, "ADZUNA_APP_ID")
        app_key = settings_store.get(db, "ADZUNA_APP_KEY")
        if not (app_id and app_key):
            raise ProviderError("Adzuna app id / app key not configured")
        country = (settings_store.get(db, "ADZUNA_COUNTRY") or "in").lower()

        jobs: list[RawJob] = []
        seen: set[str] = set()
        per_page = min(50, max(10, query.limit_per_provider))

        for keyword in query.keywords[:4]:
            params = {
                "app_id": app_id,
                "app_key": app_key,
                "results_per_page": per_page,
                "what": keyword,
                "max_days_old": query.max_days_old,
                "sort_by": "date",
                "content-type": "application/json",
            }
            if query.primary_location:
                params["where"] = query.primary_location.split(",")[0].strip()
            try:
                with httpx.Client(timeout=30.0, follow_redirects=True) as client:
                    resp = client.get(
                        API.format(country=country, page=1),
                        params=params,
                        headers={"User-Agent": "job-search-dashboard/1.0"},
                    )
                if resp.status_code == 401:
                    raise ProviderError("Adzuna rejected the credentials (401)")
                if resp.status_code >= 400:
                    raise ProviderError(f"Adzuna returned HTTP {resp.status_code}")
                data = resp.json()
            except ProviderError:
                raise
            except Exception as exc:
                raise ProviderError(f"Adzuna request failed: {exc}") from exc

            for item in data.get("results", []):
                ext = str(item.get("id") or "")
                if ext and ext in seen:
                    continue
                seen.add(ext)
                loc = (item.get("location") or {}).get("display_name", "")
                desc = strip_html(item.get("description") or "")
                jobs.append(
                    RawJob(
                        source=self.key,
                        source_label=self.label,
                        external_id=ext,
                        title=(item.get("title") or "").strip(),
                        company=((item.get("company") or {}).get("display_name") or "").strip(),
                        location=loc,
                        is_remote="remote" in f"{loc} {desc}".lower(),
                        description=desc,
                        url=item.get("redirect_url") or "",
                        apply_url=item.get("redirect_url") or "",
                        salary_min=item.get("salary_min"),
                        salary_max=item.get("salary_max"),
                        salary_currency="INR" if country == "in" else "",
                        salary_text=(
                            "Estimated" if item.get("salary_is_predicted") in ("1", 1, True) else ""
                        ),
                        posted_at=parse_dt(item.get("created")),
                        raw={"contract_time": item.get("contract_time"),
                             "category": (item.get("category") or {}).get("label")},
                    )
                )
            if len(jobs) >= query.limit_per_provider:
                break
        return jobs[: query.limit_per_provider]
