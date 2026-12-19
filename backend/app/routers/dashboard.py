"""Dashboard overview metrics."""
from __future__ import annotations

from collections import OrderedDict
from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user, get_profile
from ..models import APPLIED_STATUSES, STATUSES, Application, Contact, DiscoveryRun, Job, Profile, User
from ..providers import registry
from ..schemas import DashboardOut, DiscoveryRunOut
from ..services import ai

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])

MATCH_THRESHOLD = 60.0


@router.get("", response_model=DashboardOut)
def overview(
    user: User = Depends(get_current_user),
    profile: Profile = Depends(get_profile),
    db: Session = Depends(get_db),
) -> DashboardOut:
    uid = user.id
    now = datetime.now(timezone.utc)
    day_ago = now - timedelta(hours=24)

    def count(stmt) -> int:
        return db.execute(stmt).scalar_one() or 0

    visible = (Job.user_id == uid, Job.is_hidden.is_(False))

    total_jobs = count(select(func.count(Job.id)).where(*visible))
    new_today = count(
        select(func.count(Job.id)).where(*visible, Job.posted_at.is_not(None), Job.posted_at >= day_ago)
    )
    discovered_today = count(select(func.count(Job.id)).where(*visible, Job.discovered_at >= day_ago))
    matching_jobs = count(select(func.count(Job.id)).where(*visible, Job.match_score >= MATCH_THRESHOLD))

    shortlisted = count(
        select(func.count(Application.id)).where(
            Application.user_id == uid, Application.status == "shortlisted"
        )
    )
    submitted = count(
        select(func.count(Application.id)).where(
            Application.user_id == uid, Application.applied_at.is_not(None)
        )
    )
    interviews = count(
        select(func.count(Application.id)).where(
            Application.user_id == uid, Application.status == "interview_scheduled"
        )
    )
    referral_contacts = count(
        select(func.count(Contact.id)).where(Contact.user_id == uid, Contact.kind == "referral")
    )
    hr_contacts = count(
        select(func.count(Contact.id)).where(Contact.user_id == uid, Contact.kind == "hr")
    )

    def band(low: float, high: float) -> int:
        return count(select(func.count(Job.id)).where(*visible, Job.match_score >= low, Job.match_score < high))

    excellent = count(select(func.count(Job.id)).where(*visible, Job.match_score >= 90))
    good = band(75, 90)
    moderate = band(60, 75)
    low = count(select(func.count(Job.id)).where(*visible, Job.match_score < 60))

    status_counts = {s: 0 for s in STATUSES}
    for status_value, n in db.execute(
        select(Application.status, func.count(Application.id))
        .where(Application.user_id == uid)
        .group_by(Application.status)
    ).all():
        status_counts[status_value] = n

    source_counts = {
        (label or key): n
        for key, label, n in db.execute(
            select(Job.source, Job.source_label, func.count(Job.id))
            .where(*visible)
            .group_by(Job.source, Job.source_label)
            .order_by(func.count(Job.id).desc())
        ).all()
    }

    runs = (
        db.execute(
            select(DiscoveryRun)
            .where(DiscoveryRun.user_id == uid)
            .order_by(DiscoveryRun.started_at.desc())
            .limit(5)
        )
        .scalars()
        .all()
    )

    followups = []
    for application, job in db.execute(
        select(Application, Job)
        .join(Job, Job.id == Application.job_id)
        .where(
            Application.user_id == uid,
            Application.follow_up_date.is_not(None),
            Application.follow_up_date >= date.today(),
        )
        .order_by(Application.follow_up_date.asc())
        .limit(10)
    ).all():
        followups.append({
            "application_id": application.id,
            "job_id": job.id,
            "title": job.title,
            "company": job.company,
            "status": application.status,
            "follow_up_date": application.follow_up_date.isoformat(),
            "days_away": (application.follow_up_date - date.today()).days,
        })

    series: OrderedDict[str, int] = OrderedDict()
    for offset in range(29, -1, -1):
        series[(date.today() - timedelta(days=offset)).isoformat()] = 0
    for applied_at, in db.execute(
        select(Application.applied_at).where(
            Application.user_id == uid,
            Application.applied_at.is_not(None),
            Application.applied_at >= now - timedelta(days=30),
        )
    ).all():
        key = applied_at.date().isoformat()
        if key in series:
            series[key] += 1

    statuses = registry.statuses(db)
    active = [s for s in statuses if s["enabled"] and s["configured"]]
    dormant = [s["label"] for s in statuses if s["requires_credentials"] and not s["configured"]]
    note = f"{len(active)} source{'s' if len(active) != 1 else ''} active"
    if dormant:
        note += f". Awaiting partner credentials: {', '.join(dormant)}"

    return DashboardOut(
        total_jobs=total_jobs,
        new_jobs_today=max(new_today, 0) if new_today else discovered_today,
        matching_jobs=matching_jobs,
        shortlisted=shortlisted,
        applications_submitted=submitted,
        referral_contacts=referral_contacts,
        hr_contacts=hr_contacts,
        interviews_scheduled=interviews,
        excellent=excellent,
        good=good,
        moderate=moderate,
        low=low,
        status_counts=status_counts,
        source_counts=source_counts,
        recent_runs=[DiscoveryRunOut.model_validate(r) for r in runs],
        profile_ready=bool(profile.target_roles and profile.skills),
        ai_enabled=ai.is_enabled(db),
        active_providers=len(active),
        discovery_sources_note=note,
        upcoming_followups=followups,
        applications_over_time=[{"date": k, "count": v} for k, v in series.items()],
    )
