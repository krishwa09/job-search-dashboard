"""Adapters for portals that only expose jobs under a partner / employer
agreement: Naukri, Foundit, Instahyre, Indeed and LinkedIn.

None of these adapters scrape. None of them bypass a login, a paywall or an
anti-bot control. Each one stays dormant until you paste in credentials issued
by the portal itself, at which point it calls that portal's documented API.

The response mapping is deliberately tolerant: partner API payloads differ per
contract, so each field is resolved from a list of candidate key names, and the
untouched payload is preserved on the job record for auditing.
"""
from __future__ import annotations

import httpx
from sqlalchemy.orm import Session

from ..services import settings_store
from .base import JobProvider, ProviderError, RawJob, SearchQuery, parse_dt, strip_html

FIELD_CANDIDATES: dict[str, list[str]] = {
    "external_id": ["id", "jobId", "job_id", "jobid", "uuid", "referenceId", "jdURL"],
    "title": ["title", "jobTitle", "job_title", "designation", "position", "name"],
    "company": ["company", "companyName", "company_name", "employer", "employerName", "organisation"],
    "location": ["location", "jobLocation", "job_location", "city", "locations", "placeholders"],
    "description": ["description", "jobDescription", "job_description", "jd", "summary", "contents", "snippet"],
    "url": ["url", "jobUrl", "job_url", "applyUrl", "apply_url", "link", "jdURL", "redirect_url"],
    "posted_at": ["postedDate", "posted_date", "createdDate", "created", "publication_date",
                  "datePosted", "date_posted", "postedOn", "creationDate"],
    "updated_at": ["updatedDate", "modifiedDate", "lastUpdated", "updated", "updated_at"],
    "salary_text": ["salary", "salaryText", "compensation", "package", "ctc"],
    "salary_min": ["salaryMin", "salary_min", "minSalary", "minimumSalary"],
    "salary_max": ["salaryMax", "salary_max", "maxSalary", "maximumSalary"],
    "experience_text": ["experience", "experienceText", "exp", "experienceRange", "workExperience"],
    "experience_min": ["minExperience", "experienceMin", "min_experience"],
    "experience_max": ["maxExperience", "experienceMax", "max_experience"],
}

LIST_CANDIDATES = ["jobs", "jobDetails", "results", "data", "docs", "items", "elements", "content", "hits"]


def _pick(item: dict, field: str):
    for candidate in FIELD_CANDIDATES.get(field, []):
        if candidate in item and item[candidate] not in (None, "", [], {}):
            return item[candidate]
    return None


def _as_text(value) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, dict):
        for k in ("name", "displayName", "display_name", "label", "value", "title"):
            if k in value:
                return str(value[k]).strip()
        return ""
    if isinstance(value, list):
        return ", ".join(filter(None, (_as_text(v) for v in value)))
    return str(value).strip()


def _as_number(value) -> float | None:
    if value in (None, "", []):
        return None
    try:
        return float(str(value).replace(",", "").strip())
    except (TypeError, ValueError):
        return None


def _find_list(payload) -> list[dict]:
    if isinstance(payload, list):
        return [p for p in payload if isinstance(p, dict)]
    if not isinstance(payload, dict):
        return []
    for key in LIST_CANDIDATES:
        value = payload.get(key)
        if isinstance(value, list) and value and isinstance(value[0], dict):
            return value
        if isinstance(value, dict):
            nested = _find_list(value)
            if nested:
                return nested
    for value in payload.values():
        if isinstance(value, list) and value and isinstance(value[0], dict):
            return value
    return []


class PartnerProvider(JobProvider):
    """Generic authenticated REST adapter for a contracted portal API."""

    requires_credentials = True
    base_url_key = ""
    api_key_key = ""

    @property
    def credential_keys(self) -> list[str]:  # type: ignore[override]
        """Declared dynamically so `configured()` stays false until BOTH the
        endpoint and the key for this contract are present."""
        return [k for k in (self.base_url_key, self.api_key_key) if k]

    auth_header = "Authorization"
    auth_scheme = "Bearer"
    query_param_map: dict[str, str] = {"keywords": "q", "location": "location", "limit": "limit"}
    access_note = ""

    def search(self, query: SearchQuery, db: Session) -> list[RawJob]:
        base_url = settings_store.get(db, self.base_url_key)
        api_key = settings_store.get(db, self.api_key_key) if self.api_key_key else ""
        if not base_url:
            raise ProviderError(
                f"{self.label}: no endpoint configured. {self.access_note}"
            )
        if self.api_key_key and not api_key:
            raise ProviderError(
                f"{self.label}: no API credential configured. {self.access_note}"
            )

        headers = {"Accept": "application/json", "User-Agent": "job-search-dashboard/1.0"}
        if api_key:
            headers[self.auth_header] = (
                f"{self.auth_scheme} {api_key}" if self.auth_scheme else api_key
            )

        jobs: list[RawJob] = []
        seen: set[str] = set()
        for keyword in query.keywords[:3]:
            params = {
                self.query_param_map.get("keywords", "q"): keyword,
                self.query_param_map.get("limit", "limit"): min(50, query.limit_per_provider),
            }
            if query.primary_location:
                params[self.query_param_map.get("location", "location")] = query.primary_location
            try:
                with httpx.Client(timeout=40.0, follow_redirects=True) as client:
                    resp = client.get(base_url, params=params, headers=headers)
                if resp.status_code in (401, 403):
                    raise ProviderError(
                        f"{self.label} rejected the credentials (HTTP {resp.status_code}). "
                        "Check that the key is active and the endpoint matches your contract."
                    )
                if resp.status_code >= 400:
                    raise ProviderError(f"{self.label} returned HTTP {resp.status_code}")
                payload = resp.json()
            except ProviderError:
                raise
            except Exception as exc:
                raise ProviderError(f"{self.label} request failed: {exc}") from exc

            for item in _find_list(payload):
                job = self._map(item)
                if not job or not job.title:
                    continue
                dedupe_key = job.external_id or job.url or f"{job.title}|{job.company}"
                if dedupe_key in seen:
                    continue
                seen.add(dedupe_key)
                jobs.append(job)
            if len(jobs) >= query.limit_per_provider:
                break
        return jobs[: query.limit_per_provider]

    def _map(self, item: dict) -> RawJob | None:
        description = strip_html(_as_text(_pick(item, "description")))
        location = _as_text(_pick(item, "location"))
        url = _as_text(_pick(item, "url"))
        return RawJob(
            source=self.key,
            source_label=self.label,
            external_id=_as_text(_pick(item, "external_id")),
            title=_as_text(_pick(item, "title")),
            company=_as_text(_pick(item, "company")),
            location=location,
            is_remote="remote" in f"{location} {description[:800]}".lower(),
            description=description,
            url=url,
            apply_url=url,
            salary_min=_as_number(_pick(item, "salary_min")),
            salary_max=_as_number(_pick(item, "salary_max")),
            salary_text=_as_text(_pick(item, "salary_text")),
            experience_min=_as_number(_pick(item, "experience_min")),
            experience_max=_as_number(_pick(item, "experience_max")),
            experience_text=_as_text(_pick(item, "experience_text")),
            posted_at=parse_dt(_pick(item, "posted_at")),
            source_updated_at=parse_dt(_pick(item, "updated_at")),
            raw=item if len(str(item)) < 20000 else {"truncated": True},
        )


class NaukriProvider(PartnerProvider):
    key = "naukri"
    label = "Naukri"
    base_url_key = "NAUKRI_API_BASE"
    api_key_key = "NAUKRI_API_KEY"
    docs_url = "https://www.naukri.com/recruit/contact-us"
    region_note = "India's largest portal. No public job-search API."
    access_note = (
        "Naukri does not publish an open job-search API. Access is granted through an "
        "Infoedge partner or enterprise agreement; once you have an endpoint and key, "
        "paste them in Settings and this adapter goes live. Meanwhile Jooble and Adzuna "
        "surface a large share of Naukri-originated listings, and you can import any "
        "Naukri posting by URL from Discover Jobs."
    )


class FounditProvider(PartnerProvider):
    key = "foundit"
    label = "Foundit (Monster)"
    base_url_key = "FOUNDIT_API_BASE"
    api_key_key = "FOUNDIT_API_KEY"
    docs_url = "https://www.foundit.in/"
    region_note = "Formerly Monster India. Partner API only."
    access_note = (
        "Foundit exposes jobs to partners under a commercial agreement. Add the endpoint "
        "and key issued to you in Settings to activate this source."
    )


class InstahyreProvider(PartnerProvider):
    key = "instahyre"
    label = "Instahyre"
    base_url_key = "INSTAHYRE_API_BASE"
    api_key_key = "INSTAHYRE_API_KEY"
    docs_url = "https://www.instahyre.com/"
    region_note = "Curated Indian tech roles. Partner API only."
    access_note = (
        "Instahyre has no public job-search API. If you are given partner access, add the "
        "endpoint and key in Settings to activate this source."
    )


class IndeedProvider(PartnerProvider):
    key = "indeed"
    label = "Indeed"
    base_url_key = "INDEED_API_BASE"
    api_key_key = "INDEED_PUBLISHER_ID"
    auth_scheme = ""
    auth_header = "X-API-Key"
    docs_url = "https://docs.indeed.com/"
    region_note = "Indeed retired its open Publisher API; access is now partner-only."
    access_note = (
        "Indeed closed its public Publisher job-search API. Current access runs through "
        "the Indeed Partner programme or an employer ATS integration. Add your endpoint "
        "and key in Settings to activate this source."
    )


class LinkedInProvider(PartnerProvider):
    key = "linkedin"
    label = "LinkedIn Jobs"
    base_url_key = "LINKEDIN_API_BASE"
    api_key_key = "LINKEDIN_ACCESS_TOKEN"
    docs_url = "https://learn.microsoft.com/en-us/linkedin/talent/job-postings"
    region_note = "LinkedIn's APIs cover posting jobs, not searching them."
    access_note = (
        "LinkedIn offers no third-party job-search API: its Talent Solutions APIs let "
        "approved partners publish jobs, not query them, and automated collection from "
        "linkedin.com breaches their User Agreement. Use the LinkedIn search links this "
        "app builds for you, or import a specific posting by URL from Discover Jobs."
    )
