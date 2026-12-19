"""Public job board APIs that need no credentials.

These are open, documented endpoints intended for programmatic use. They skew
remote/global, which is why Adzuna and Jooble carry the India-specific load.
"""
from __future__ import annotations

import httpx
from sqlalchemy.orm import Session

from ..services import settings_store
from .base import JobProvider, ProviderError, RawJob, SearchQuery, parse_dt, strip_html

UA = {"User-Agent": "job-search-dashboard/1.0"}


def _get(url: str, params: dict | None = None, label: str = "provider") -> dict:
    try:
        with httpx.Client(timeout=30.0, follow_redirects=True) as client:
            resp = client.get(url, params=params or {}, headers=UA)
        if resp.status_code >= 400:
            raise ProviderError(f"{label} returned HTTP {resp.status_code}")
        return resp.json()
    except ProviderError:
        raise
    except Exception as exc:
        raise ProviderError(f"{label} request failed: {exc}") from exc


class RemotiveProvider(JobProvider):
    key = "remotive"
    label = "Remotive"
    docs_url = "https://remotive.com/api-documentation"
    region_note = "Open API, no key. Remote-first roles, worldwide."

    def search(self, query: SearchQuery, db: Session) -> list[RawJob]:
        jobs: list[RawJob] = []
        seen: set[str] = set()
        for keyword in query.keywords[:3]:
            data = _get(
                "https://remotive.com/api/remote-jobs",
                {"search": keyword, "limit": min(50, query.limit_per_provider)},
                self.label,
            )
            for item in data.get("jobs", []) or []:
                ext = str(item.get("id") or "")
                if ext in seen:
                    continue
                seen.add(ext)
                jobs.append(
                    RawJob(
                        source=self.key,
                        source_label=self.label,
                        external_id=ext,
                        title=(item.get("title") or "").strip(),
                        company=(item.get("company_name") or "").strip(),
                        location=item.get("candidate_required_location") or "Remote",
                        is_remote=True,
                        description=strip_html(item.get("description") or ""),
                        url=item.get("url") or "",
                        apply_url=item.get("url") or "",
                        salary_text=(item.get("salary") or "").strip(),
                        posted_at=parse_dt(item.get("publication_date")),
                        raw={"category": item.get("category"), "job_type": item.get("job_type")},
                    )
                )
            if len(jobs) >= query.limit_per_provider:
                break
        return jobs[: query.limit_per_provider]


class ArbeitnowProvider(JobProvider):
    key = "arbeitnow"
    label = "Arbeitnow"
    docs_url = "https://documenter.getpostman.com/view/18545278/UVJbJdKh"
    region_note = "Open API, no key. Visa-friendly and remote roles."

    def search(self, query: SearchQuery, db: Session) -> list[RawJob]:
        data = _get("https://www.arbeitnow.com/api/job-board-api", {}, self.label)
        terms = {k.lower() for k in query.keywords[:6]}
        terms |= {s.lower() for s in query.skills[:12]}
        jobs: list[RawJob] = []
        for item in data.get("data", []) or []:
            title = (item.get("title") or "").strip()
            desc = strip_html(item.get("description") or "")
            tags = [str(t).lower() for t in (item.get("tags") or [])]
            haystack = f"{title} {' '.join(tags)}".lower()
            # keep only postings that actually relate to the profile
            if terms and not any(t in haystack or t in desc.lower()[:1500] for t in terms):
                continue
            jobs.append(
                RawJob(
                    source=self.key,
                    source_label=self.label,
                    external_id=str(item.get("slug") or ""),
                    title=title,
                    company=(item.get("company_name") or "").strip(),
                    location=item.get("location") or "",
                    is_remote=bool(item.get("remote")),
                    description=desc,
                    url=item.get("url") or "",
                    apply_url=item.get("url") or "",
                    posted_at=parse_dt(item.get("created_at")),
                    raw={"tags": item.get("tags"), "job_types": item.get("job_types")},
                )
            )
            if len(jobs) >= query.limit_per_provider:
                break
        return jobs


class JobicyProvider(JobProvider):
    key = "jobicy"
    label = "Jobicy"
    docs_url = "https://jobicy.com/jobs-rss-feed"
    region_note = "Open API, no key. Remote roles with salary bands."

    def search(self, query: SearchQuery, db: Session) -> list[RawJob]:
        jobs: list[RawJob] = []
        seen: set[str] = set()
        for keyword in query.keywords[:3]:
            data = _get(
                "https://jobicy.com/api/v2/remote-jobs",
                {"count": min(50, query.limit_per_provider), "tag": keyword},
                self.label,
            )
            for item in data.get("jobs", []) or []:
                ext = str(item.get("id") or "")
                if ext in seen:
                    continue
                seen.add(ext)
                jobs.append(
                    RawJob(
                        source=self.key,
                        source_label=self.label,
                        external_id=ext,
                        title=(item.get("jobTitle") or "").strip(),
                        company=(item.get("companyName") or "").strip(),
                        location=item.get("jobGeo") or "Remote",
                        is_remote=True,
                        description=strip_html(item.get("jobDescription") or item.get("jobExcerpt") or ""),
                        url=item.get("url") or "",
                        apply_url=item.get("url") or "",
                        salary_min=item.get("annualSalaryMin") or None,
                        salary_max=item.get("annualSalaryMax") or None,
                        salary_currency=(item.get("salaryCurrency") or "").upper(),
                        posted_at=parse_dt(item.get("pubDate")),
                        raw={"level": item.get("jobLevel"), "industry": item.get("jobIndustry")},
                    )
                )
            if len(jobs) >= query.limit_per_provider:
                break
        return jobs[: query.limit_per_provider]


class TheMuseProvider(JobProvider):
    key = "themuse"
    label = "The Muse"
    credential_keys: list[str] = []
    docs_url = "https://www.themuse.com/developers/api/v2"
    region_note = "Open API; an optional free key raises the rate limit."
    enabled_by_default = False

    def search(self, query: SearchQuery, db: Session) -> list[RawJob]:
        params: dict = {"page": 0, "descending": "true"}
        api_key = settings_store.get(db, "THEMUSE_API_KEY")
        if api_key:
            params["api_key"] = api_key
        if query.primary_location:
            params["location"] = query.primary_location
        data = _get("https://www.themuse.com/api/public/jobs", params, self.label)

        terms = {k.lower() for k in query.keywords[:6]}
        jobs: list[RawJob] = []
        for item in data.get("results", []) or []:
            title = (item.get("name") or "").strip()
            if terms and not any(t in title.lower() for t in terms):
                continue
            locations = ", ".join(l.get("name", "") for l in (item.get("locations") or []))
            jobs.append(
                RawJob(
                    source=self.key,
                    source_label=self.label,
                    external_id=str(item.get("id") or ""),
                    title=title,
                    company=((item.get("company") or {}).get("name") or "").strip(),
                    location=locations,
                    is_remote="remote" in locations.lower(),
                    description=strip_html(item.get("contents") or ""),
                    url=(item.get("refs") or {}).get("landing_page", ""),
                    apply_url=(item.get("refs") or {}).get("landing_page", ""),
                    posted_at=parse_dt(item.get("publication_date")),
                    raw={"levels": [l.get("name") for l in (item.get("levels") or [])]},
                )
            )
            if len(jobs) >= query.limit_per_provider:
                break
        return jobs
