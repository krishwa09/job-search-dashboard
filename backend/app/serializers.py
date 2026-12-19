"""Shared response construction."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from .models import Contact, Job
from .schemas import ApplicationOut, ContactOut, JobOut, LinkedInSearchLink
from .services.contacts import linkedin_search_links


def _aware(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def days_since(value: datetime | None) -> int | None:
    value = _aware(value)
    if value is None:
        return None
    delta = datetime.now(timezone.utc) - value
    return max(0, delta.days)


def job_to_out(job: Job, contacts: list[Contact] | None = None, include_description: bool = True) -> JobOut:
    contacts = contacts if contacts is not None else list(job.contacts or [])
    referrals = sorted(
        (c for c in contacts if c.kind == "referral"),
        key=lambda c: c.relevance_score,
        reverse=True,
    )
    hr = sorted(
        (c for c in contacts if c.kind == "hr"),
        key=lambda c: c.relevance_score,
        reverse=True,
    )

    posted = _aware(job.posted_at)
    is_new = bool(posted and posted >= datetime.now(timezone.utc) - timedelta(hours=24))

    out = JobOut.model_validate(job)
    out.days_since_posted = days_since(job.posted_at)
    out.is_new_today = is_new
    out.application = ApplicationOut.model_validate(job.application) if job.application else None
    out.referral_contacts = [ContactOut.model_validate(c) for c in referrals]
    out.hr_contacts = [ContactOut.model_validate(c) for c in hr]
    out.linkedin_search_links = [
        LinkedInSearchLink(**link) for link in linkedin_search_links(job.company, job.title)
    ]
    if not include_description:
        out.description = ""
    return out
