"""Job discovery, listing, filtering and manual import."""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import String, distinct, func, or_, select
from sqlalchemy.orm import Session, selectinload

from ..database import get_db
from ..deps import get_current_user, get_profile
from ..models import Application, DiscoveryRun, Job, Profile, User, utcnow
from ..schemas import (
    DiscoverIn,
    DiscoveryRunOut,
    JobImportIn,
    JobListOut,
    JobOut,
    JobPatch,
)
from ..serializers import job_to_out
from ..services import dedupe, discovery, matching
from ..services.discovery import summarize_description

router = APIRouter(prefix="/api/jobs", tags=["jobs"])

SORTS = {
    "match": (Job.match_score.desc().nullslast(), Job.posted_at.desc().nullslast()),
    "newest": (Job.posted_at.desc().nullslast(), Job.discovered_at.desc()),
    "discovered": (Job.discovered_at.desc(),),
    "salary": (Job.salary_max.desc().nullslast(),),
    "company": (Job.company.asc(),),
}


def _base_query(user_id: int):
    return select(Job).where(Job.user_id == user_id).options(
        selectinload(Job.contacts), selectinload(Job.application)
    )


def _apply_filters(
    stmt,
    *,
    search: str | None,
    company: str | None,
    location: str | None,
    source: str | None,
    skills: list[str] | None,
    min_score: float | None,
    max_score: float | None,
    category: str | None,
    posted_within_days: int | None,
    min_experience: float | None,
    max_experience: float | None,
    min_salary: float | None,
    remote_only: bool,
    include_hidden: bool,
    status_filter: str | None,
    applied: bool | None,
    shortlisted: bool | None,
    untracked: bool | None,
):
    if not include_hidden:
        stmt = stmt.where(Job.is_hidden.is_(False))
    if search:
        like = f"%{search.lower()}%"
        stmt = stmt.where(
            or_(
                func.lower(Job.title).like(like),
                func.lower(Job.company).like(like),
                func.lower(Job.description).like(like),
            )
        )
    if company:
        stmt = stmt.where(func.lower(Job.company).like(f"%{company.lower()}%"))
    if location:
        stmt = stmt.where(func.lower(Job.location).like(f"%{location.lower()}%"))
    if source:
        stmt = stmt.where(Job.source == source)
    if skills:
        for skill in skills:
            stmt = stmt.where(func.lower(func.cast(Job.skills, String)).like(f"%{skill.lower()}%"))
    if min_score is not None:
        stmt = stmt.where(Job.match_score >= min_score)
    if max_score is not None:
        stmt = stmt.where(Job.match_score <= max_score)
    if category:
        stmt = stmt.where(Job.match_category == category)
    if posted_within_days is not None:
        cutoff = datetime.now(timezone.utc) - timedelta(days=posted_within_days)
        stmt = stmt.where(or_(Job.posted_at >= cutoff, Job.discovered_at >= cutoff))
    if min_experience is not None:
        stmt = stmt.where(or_(Job.experience_min.is_(None), Job.experience_min >= min_experience))
    if max_experience is not None:
        stmt = stmt.where(or_(Job.experience_min.is_(None), Job.experience_min <= max_experience))
    if min_salary is not None:
        stmt = stmt.where(
            or_(Job.salary_max >= min_salary, Job.salary_min >= min_salary)
        )
    if remote_only:
        stmt = stmt.where(Job.is_remote.is_(True))

    if status_filter:
        stmt = stmt.join(Application, Application.job_id == Job.id).where(
            Application.status == status_filter
        )
    elif applied:
        stmt = stmt.join(Application, Application.job_id == Job.id).where(
            Application.applied_at.is_not(None)
        )
    elif shortlisted:
        stmt = stmt.join(Application, Application.job_id == Job.id).where(
            Application.status == "shortlisted"
        )
    elif untracked:
        stmt = stmt.outerjoin(Application, Application.job_id == Job.id).where(
            Application.id.is_(None)
        )
    return stmt


@router.get("", response_model=JobListOut)
def list_jobs(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    sort: str = Query("match"),
    search: str | None = None,
    company: str | None = None,
    location: str | None = None,
    source: str | None = None,
    skills: list[str] | None = Query(None),
    min_score: float | None = Query(None, ge=0, le=100),
    max_score: float | None = Query(None, ge=0, le=100),
    category: str | None = None,
    posted_within_days: int | None = Query(None, ge=1, le=365),
    min_experience: float | None = None,
    max_experience: float | None = None,
    min_salary: float | None = None,
    remote_only: bool = False,
    include_hidden: bool = False,
    status_filter: str | None = Query(None, alias="status"),
    applied: bool | None = None,
    shortlisted: bool | None = None,
    untracked: bool | None = None,
) -> JobListOut:
    filters = dict(
        search=search, company=company, location=location, source=source, skills=skills,
        min_score=min_score, max_score=max_score, category=category,
        posted_within_days=posted_within_days, min_experience=min_experience,
        max_experience=max_experience, min_salary=min_salary, remote_only=remote_only,
        include_hidden=include_hidden, status_filter=status_filter, applied=applied,
        shortlisted=shortlisted, untracked=untracked,
    )
    stmt = _apply_filters(_base_query(user.id), **filters)
    count_stmt = _apply_filters(
        select(func.count(distinct(Job.id))).where(Job.user_id == user.id), **filters
    )
    total = db.execute(count_stmt).scalar_one()

    order = SORTS.get(sort, SORTS["match"])
    stmt = stmt.order_by(*order).offset((page - 1) * page_size).limit(page_size)
    jobs = db.execute(stmt).unique().scalars().all()

    return JobListOut(
        items=[job_to_out(j, include_description=False) for j in jobs],
        total=total,
        page=page,
        page_size=page_size,
        pages=max(1, (total + page_size - 1) // page_size),
    )


@router.get("/filter-options")
def filter_options(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    companies = db.execute(
        select(Job.company, func.count(Job.id))
        .where(Job.user_id == user.id, Job.is_hidden.is_(False))
        .group_by(Job.company)
        .order_by(func.count(Job.id).desc())
        .limit(200)
    ).all()
    locations = db.execute(
        select(Job.location, func.count(Job.id))
        .where(Job.user_id == user.id, Job.is_hidden.is_(False), Job.location != "")
        .group_by(Job.location)
        .order_by(func.count(Job.id).desc())
        .limit(200)
    ).all()
    sources = db.execute(
        select(Job.source, Job.source_label, func.count(Job.id))
        .where(Job.user_id == user.id)
        .group_by(Job.source, Job.source_label)
        .order_by(func.count(Job.id).desc())
    ).all()

    skill_counts: dict[str, int] = {}
    for (skills,) in db.execute(
        select(Job.skills).where(Job.user_id == user.id, Job.is_hidden.is_(False))
    ).all():
        for skill in skills or []:
            skill_counts[skill] = skill_counts.get(skill, 0) + 1

    return {
        "companies": [{"value": c, "count": n} for c, n in companies if c],
        "locations": [{"value": l, "count": n} for l, n in locations if l],
        "sources": [{"value": s, "label": lbl or s, "count": n} for s, lbl, n in sources],
        "skills": [
            {"value": k, "count": v}
            for k, v in sorted(skill_counts.items(), key=lambda kv: kv[1], reverse=True)[:120]
        ],
    }


@router.post("/discover", response_model=DiscoveryRunOut)
def discover(
    payload: DiscoverIn,
    user: User = Depends(get_current_user),
    profile: Profile = Depends(get_profile),
    db: Session = Depends(get_db),
) -> DiscoveryRunOut:
    if not (profile.target_roles or profile.search_keywords):
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "Add at least one target role on My Profile (or upload a resume) before discovering jobs.",
        )
    run = discovery.run_discovery(
        db,
        user,
        profile,
        trigger="manual",
        provider_keys=payload.providers,
        max_days_old=payload.max_days_old,
        limit_per_provider=payload.limit_per_provider,
        score_with_ai=payload.score_with_ai,
    )
    return DiscoveryRunOut.model_validate(run)


@router.get("/runs", response_model=list[DiscoveryRunOut])
def discovery_runs(
    user: User = Depends(get_current_user), db: Session = Depends(get_db), limit: int = 10
) -> list[DiscoveryRunOut]:
    rows = (
        db.execute(
            select(DiscoveryRun)
            .where(DiscoveryRun.user_id == user.id)
            .order_by(DiscoveryRun.started_at.desc())
            .limit(limit)
        )
        .scalars()
        .all()
    )
    return [DiscoveryRunOut.model_validate(r) for r in rows]


@router.post("/import", response_model=JobOut, status_code=status.HTTP_201_CREATED)
def import_job(
    payload: JobImportIn,
    user: User = Depends(get_current_user),
    profile: Profile = Depends(get_profile),
    db: Session = Depends(get_db),
) -> JobOut:
    """Add a posting by hand - the practical path for Naukri / LinkedIn jobs.

    Paste the URL and the job description text; it is then scored, deduplicated
    and tracked exactly like a job found by a provider.
    """
    if not payload.title.strip():
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "A job title is required")

    host = ""
    m = re.search(r"https?://(?:www\.)?([^/]+)", payload.url or "")
    if m:
        host = m.group(1).lower()
    source_map = {
        "naukri.com": ("naukri", "Naukri"),
        "linkedin.com": ("linkedin", "LinkedIn Jobs"),
        "foundit.in": ("foundit", "Foundit (Monster)"),
        "monsterindia.com": ("foundit", "Foundit (Monster)"),
        "instahyre.com": ("instahyre", "Instahyre"),
        "indeed.com": ("indeed", "Indeed"),
        "indeed.co.in": ("indeed", "Indeed"),
    }
    source, label = "manual", payload.source_label or "Imported"
    for domain, (key, nice) in source_map.items():
        if host.endswith(domain):
            source, label = key, nice
            break

    fingerprint = dedupe.fingerprint(payload.company, payload.title, payload.location)
    existing = db.execute(
        select(Job).where(Job.user_id == user.id, Job.fingerprint == fingerprint)
    ).scalars().first()
    if existing is not None:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"That job is already saved (id {existing.id}) from {existing.source_label or existing.source}.",
        )

    exp_min, exp_max, exp_text = matching.parse_experience_requirement(payload.description)
    sal_min, sal_max, sal_text = matching.parse_salary_from_text(
        f"{payload.salary_text} {payload.description[:3000]}"
    )

    job = Job(
        user_id=user.id,
        source=source,
        source_label=label,
        external_id="",
        title=payload.title.strip()[:500],
        company=(payload.company.strip() or "Not stated")[:500],
        location=payload.location.strip()[:500],
        is_remote=bool(re.search(r"\bremote\b", f"{payload.location} {payload.description[:1500]}", re.I)),
        description=payload.description or "",
        description_summary=summarize_description(payload.description or ""),
        skills=matching.required_skills(payload.title, payload.description or ""),
        salary_min=sal_min,
        salary_max=sal_max,
        salary_currency="INR" if sal_min else "",
        salary_text=(payload.salary_text or sal_text)[:250],
        experience_min=exp_min,
        experience_max=exp_max,
        experience_text=exp_text[:120],
        url=payload.url,
        apply_url=payload.url,
        posted_at=payload.posted_at or utcnow(),
        fingerprint=fingerprint,
        link_status="unchecked",
        raw={"imported": True},
    )
    matching.apply_score(job, profile, db=db, use_ai=False)
    db.add(job)
    db.commit()
    db.refresh(job)
    return job_to_out(job, contacts=[])


@router.get("/{job_id}", response_model=JobOut)
def get_job(
    job_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> JobOut:
    job = db.get(Job, job_id)
    if job is None or job.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Job not found")
    return job_to_out(job)


@router.patch("/{job_id}", response_model=JobOut)
def patch_job(
    job_id: int,
    payload: JobPatch,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> JobOut:
    job = db.get(Job, job_id)
    if job is None or job.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Job not found")
    data = payload.model_dump(exclude_unset=True)
    for key, value in data.items():
        if value is not None:
            setattr(job, key, value)
    db.commit()
    db.refresh(job)
    return job_to_out(job)


@router.delete("/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_job(
    job_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> None:
    job = db.get(Job, job_id)
    if job is None or job.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Job not found")
    db.delete(job)
    db.commit()


@router.post("/{job_id}/rescore", response_model=JobOut)
def rescore_job(
    job_id: int,
    use_ai: bool = Query(True),
    user: User = Depends(get_current_user),
    profile: Profile = Depends(get_profile),
    db: Session = Depends(get_db),
) -> JobOut:
    job = db.get(Job, job_id)
    if job is None or job.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Job not found")
    matching.apply_score(job, profile, db=db, use_ai=use_ai)
    db.commit()
    db.refresh(job)
    return job_to_out(job)


@router.post("/rescore-all")
def rescore_all(
    use_ai: bool = Query(False),
    limit: int | None = Query(None, ge=1, le=200),
    user: User = Depends(get_current_user),
    profile: Profile = Depends(get_profile),
    db: Session = Depends(get_db),
) -> dict:
    count = discovery.rescore_all(db, user, profile, use_ai=use_ai, limit=limit)
    return {"rescored": count, "used_ai": use_ai}


@router.post("/{job_id}/check-link", response_model=JobOut)
def check_link(
    job_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> JobOut:
    """Flag postings whose link has expired or gone dead."""
    job = db.get(Job, job_id)
    if job is None or job.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Job not found")
    target = job.apply_url or job.url
    if not target:
        job.link_status = "missing"
    else:
        try:
            with httpx.Client(timeout=15.0, follow_redirects=True) as client:
                resp = client.head(target, headers={"User-Agent": "job-search-dashboard/1.0"})
                if resp.status_code >= 400 or resp.status_code == 405:
                    resp = client.get(target, headers={"User-Agent": "job-search-dashboard/1.0"})
            if resp.status_code == 404 or resp.status_code == 410:
                job.link_status = "expired"
            elif resp.status_code >= 400:
                job.link_status = "unreachable"
            else:
                body = (resp.text or "")[:6000].lower() if resp.request.method == "GET" else ""
                if any(p in body for p in ("no longer accepting", "job has expired", "position has been filled", "this job is no longer")):
                    job.link_status = "expired"
                else:
                    job.link_status = "ok"
        except Exception:
            job.link_status = "unreachable"
    job.link_checked_at = utcnow()
    db.commit()
    db.refresh(job)
    return job_to_out(job)
