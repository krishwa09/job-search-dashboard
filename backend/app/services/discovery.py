"""Job discovery: query every configured provider, deduplicate, score, persist."""
from __future__ import annotations

import logging
import re
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import DiscoveryRun, Job, Profile, User, utcnow
from ..providers import registry
from ..providers.base import ProviderError, RawJob, SearchQuery
from . import dedupe, geo, matching, settings_store
from .skills import extract_skills

log = logging.getLogger(__name__)

def as_aware(value: datetime | None) -> datetime | None:
    """SQLite hands back naive datetimes even for timezone-aware columns, so
    anything read from the database is normalised to UTC before comparison."""
    if value is None:
        return None
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


SUMMARY_ANCHORS = re.compile(
    r"(?:about the role|the role|role overview|job summary|responsibilities|"
    r"what you.{0,5}ll do|position summary|job description)\s*:?\s*",
    re.I,
)


def summarize_description(text: str, limit: int = 420) -> str:
    """Short, honest extractive summary - no generated claims."""
    if not text:
        return ""
    body = text
    m = SUMMARY_ANCHORS.search(text)
    if m and m.end() < len(text) - 80:
        body = text[m.end():]
    body = re.sub(r"\s+", " ", body).strip()
    if len(body) <= limit:
        return body
    cut = body[:limit]
    for sep in (". ", "; ", " • "):
        idx = cut.rfind(sep)
        if idx > limit * 0.5:
            return cut[: idx + 1].strip()
    return cut.rsplit(" ", 1)[0].strip() + "…"


def location_policy(db: Session) -> str:
    """Which country filter discovery applies. Settings page overrides .env."""
    value = (settings_store.get(db, "JOB_LOCATION_POLICY") or geo.DEFAULT_POLICY).strip()
    return value if value in geo.POLICIES or value == "off" else geo.DEFAULT_POLICY


def build_query(profile: Profile, max_days_old: int = 30, limit_per_provider: int = 50) -> SearchQuery:
    keywords: list[str] = []
    for value in (profile.target_roles or []) + (profile.search_keywords or []):
        value = (value or "").strip()
        if value and value.lower() not in {k.lower() for k in keywords}:
            keywords.append(value)
    if not keywords:
        keywords = ["software engineer"]

    locations = [l for l in (profile.preferred_locations or []) if (l or "").strip()]
    if not locations and profile.location:
        locations = [profile.location]
    if not locations:
        locations = ["India"]

    return SearchQuery(
        keywords=keywords[:6],
        skills=list(profile.skills or [])[:30],
        locations=locations,
        experience_years=profile.total_experience_years or 0.0,
        include_remote=bool(profile.open_to_remote),
        max_days_old=max_days_old,
        limit_per_provider=limit_per_provider,
    )


def _enrich(raw: RawJob) -> None:
    """Fill in anything the provider did not give us, from the description."""
    text = f"{raw.title}\n{raw.description}"
    if raw.experience_min is None and raw.experience_max is None:
        lo, hi, label = matching.parse_experience_requirement(raw.description or raw.title)
        raw.experience_min, raw.experience_max = lo, hi
        if label and not raw.experience_text:
            raw.experience_text = label
    if raw.salary_min is None and raw.salary_max is None:
        lo, hi, label = matching.parse_salary_from_text(f"{raw.salary_text} {raw.description[:3000]}")
        if lo is not None:
            raw.salary_min, raw.salary_max = lo, hi
            raw.salary_currency = raw.salary_currency or "INR"
            if label and not raw.salary_text:
                raw.salary_text = label
    if not raw.company_domain and raw.url:
        m = re.search(r"https?://([^/]+)", raw.url)
        if m:
            raw.company_domain = ""  # posting host is the portal, not the employer
    _ = extract_skills(text, limit=1)  # warm the matcher's vocabulary cache


def _to_job(user_id: int, raw: RawJob, profile: Profile) -> Job:
    jd_skills = matching.required_skills(raw.title, raw.description)
    return Job(
        user_id=user_id,
        source=raw.source,
        source_label=raw.source_label,
        external_id=raw.external_id or "",
        title=raw.title[:500],
        company=(raw.company or "Not stated")[:500],
        company_domain=raw.company_domain or "",
        location=(raw.location or "")[:500],
        is_remote=bool(raw.is_remote),
        description=raw.description or "",
        description_summary=summarize_description(raw.description or ""),
        skills=jd_skills,
        salary_min=raw.salary_min,
        salary_max=raw.salary_max,
        salary_currency=raw.salary_currency or "",
        salary_text=(raw.salary_text or "")[:250],
        experience_min=raw.experience_min,
        experience_max=raw.experience_max,
        experience_text=(raw.experience_text or "")[:120],
        url=raw.url or "",
        apply_url=raw.apply_url or raw.url or "",
        posted_at=raw.posted_at,
        source_updated_at=raw.source_updated_at,
        fingerprint=dedupe.fingerprint(raw.company, raw.title, raw.location),
        raw=raw.raw if isinstance(raw.raw, dict) else {},
    )


def _find_fuzzy_duplicate(db: Session, user_id: int, raw: RawJob, horizon_days: int = 75) -> Job | None:
    """Look for the same vacancy already stored under a different fingerprint."""
    company_norm = dedupe.normalize_company(raw.company)
    if not company_norm:
        return None
    since = datetime.now(timezone.utc) - timedelta(days=horizon_days)
    candidates = (
        db.execute(
            select(Job)
            .where(Job.user_id == user_id, Job.discovered_at >= since, Job.duplicate_of_id.is_(None))
            .order_by(Job.discovered_at.desc())
            .limit(600)
        )
        .scalars()
        .all()
    )
    for existing in candidates:
        if dedupe.normalize_company(existing.company) != company_norm:
            continue
        if dedupe.is_duplicate(
            raw.company, raw.title, raw.location,
            existing.company, existing.title, existing.location,
        ):
            return existing
    return None


def run_discovery(
    db: Session,
    user: User,
    profile: Profile,
    trigger: str = "manual",
    provider_keys: list[str] | None = None,
    max_days_old: int = 30,
    limit_per_provider: int = 50,
    score_with_ai: bool = False,
) -> DiscoveryRun:
    run = DiscoveryRun(user_id=user.id, trigger=trigger, status="running")
    db.add(run)
    db.commit()
    db.refresh(run)

    query = build_query(profile, max_days_old=max_days_old, limit_per_provider=limit_per_provider)
    keys = provider_keys if provider_keys is not None else registry.enabled_keys(db)
    policy = location_policy(db)
    report: list[dict] = []
    fetched = inserted = duplicates = filtered_out = 0

    for key in keys:
        provider = registry.get(key)
        if provider is None:
            report.append({"provider": key, "status": "unknown", "message": "No such provider", "fetched": 0, "added": 0})
            continue

        entry = {"provider": key, "label": provider.label, "status": "ok",
                 "message": "", "fetched": 0, "added": 0, "duplicates": 0,
                 "filtered_out": 0}
        try:
            results = provider.search(query, db)
        except ProviderError as exc:
            entry.update(status="skipped" if provider.requires_credentials else "error", message=str(exc))
            report.append(entry)
            continue
        except Exception as exc:  # pragma: no cover - defensive
            log.exception("Provider %s crashed", key)
            entry.update(status="error", message=f"Unexpected error: {exc}")
            report.append(entry)
            continue

        entry["fetched"] = len(results)
        fetched += len(results)

        for raw in results:
            if not raw.title:
                continue

            if policy != "off":
                keep, reason = geo.classify(
                    raw.location, raw.description, raw.is_remote, policy=policy
                )
                if not keep:
                    filtered_out += 1
                    entry["filtered_out"] += 1
                    if len(entry.setdefault("filtered_examples", [])) < 3:
                        entry["filtered_examples"].append(
                            f"{raw.title} — {raw.location or 'no location'} ({reason})"
                        )
                    continue

            _enrich(raw)
            fp = dedupe.fingerprint(raw.company, raw.title, raw.location)

            existing = db.execute(
                select(Job).where(Job.user_id == user.id, Job.fingerprint == fp)
            ).scalars().first()
            if existing is None:
                existing = _find_fuzzy_duplicate(db, user.id, raw)

            if existing is not None:
                duplicates += 1
                entry["duplicates"] += 1
                sources = list(existing.duplicate_sources or [])
                if raw.source != existing.source and not any(
                    s.get("source") == raw.source for s in sources
                ):
                    sources.append({
                        "source": raw.source,
                        "label": raw.source_label,
                        "url": raw.url,
                        "posted_at": raw.posted_at.isoformat() if raw.posted_at else None,
                    })
                    existing.duplicate_sources = sources
                # keep the richest description and the earliest posting date
                if len(raw.description or "") > len(existing.description or ""):
                    existing.description = raw.description
                    existing.description_summary = summarize_description(raw.description)
                existing_posted = as_aware(existing.posted_at)
                if raw.posted_at and (existing_posted is None or raw.posted_at < existing_posted):
                    existing.posted_at = raw.posted_at
                if raw.source_updated_at:
                    existing.source_updated_at = raw.source_updated_at
                continue

            job = _to_job(user.id, raw, profile)
            job.fingerprint = fp
            try:
                matching.apply_score(job, profile, db=db, use_ai=score_with_ai)
            except Exception:  # pragma: no cover - scoring must never block ingest
                log.exception("Scoring failed for %s", raw.title)
            db.add(job)
            try:
                db.commit()
            except Exception:
                db.rollback()
                duplicates += 1
                entry["duplicates"] += 1
                continue
            inserted += 1
            entry["added"] += 1

        if entry["filtered_out"] and not entry["message"]:
            entry["message"] = (
                f"{entry['filtered_out']} of {entry['fetched']} postings were outside India "
                f"and were not saved."
            )
        report.append(entry)

    run.status = "completed"
    run.finished_at = utcnow()
    run.fetched = fetched
    run.inserted = inserted
    run.duplicates = duplicates
    run.provider_report = report
    if policy != "off" and filtered_out:
        log.info("Location filter (%s) dropped %d postings outside India", policy, filtered_out)
    db.commit()
    db.refresh(run)
    return run


def rescore_all(db: Session, user: User, profile: Profile, use_ai: bool = False, limit: int | None = None) -> int:
    """Re-run matching for every stored job, e.g. after the profile changes."""
    stmt = select(Job).where(Job.user_id == user.id)
    if use_ai and limit:
        stmt = stmt.order_by(Job.match_score.desc().nullslast()).limit(limit)
    jobs = db.execute(stmt).scalars().all()
    count = 0
    for job in jobs:
        try:
            matching.apply_score(job, profile, db=db, use_ai=use_ai)
            count += 1
        except Exception:  # pragma: no cover
            log.exception("Rescore failed for job %s", job.id)
    db.commit()
    return count
