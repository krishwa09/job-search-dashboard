"""Application tracking: statuses, the Mark as Applied checkbox, and history."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status as http_status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..database import get_db
from ..deps import get_current_user
from ..models import APPLIED_STATUSES, STATUSES, Application, ApplicationEvent, Job, User, utcnow
from ..schemas import (
    ApplicationEventOut,
    ApplicationPatch,
    JobOut,
    MarkAppliedIn,
    StatusIn,
)
from ..serializers import job_to_out

router = APIRouter(prefix="/api", tags=["applications"])

STATUS_LABELS = {
    "interested": "Interested",
    "shortlisted": "Shortlisted",
    "applied": "Applied",
    "hr_contacted": "HR Contacted",
    "referral_requested": "Referral Requested",
    "assessment": "Assessment",
    "interview_scheduled": "Interview Scheduled",
    "rejected": "Rejected",
    "offer_received": "Offer Received",
}


def _snapshot(job: Job) -> dict:
    """Freeze everything needed to keep this application useful forever."""
    return {
        "captured_at": utcnow().isoformat(),
        "title": job.title,
        "company": job.company,
        "location": job.location,
        "source": job.source,
        "source_label": job.source_label,
        "url": job.url,
        "apply_url": job.apply_url,
        "posted_at": job.posted_at.isoformat() if job.posted_at else None,
        "salary_text": job.salary_text,
        "salary_min": job.salary_min,
        "salary_max": job.salary_max,
        "experience_text": job.experience_text,
        "match_score": job.match_score,
        "match_category": job.match_category,
        "skills": list(job.skills or []),
        "description_summary": job.description_summary,
        "contacts": [
            {
                "kind": c.kind,
                "full_name": c.full_name,
                "designation": c.designation,
                "company": c.company,
                "linkedin_url": c.linkedin_url,
                "email": c.email,
                "phone": c.phone,
                "source": c.source,
                "verified": c.verified,
            }
            for c in (job.contacts or [])
        ],
    }


def _get_job(db: Session, user: User, job_id: int) -> Job:
    job = db.execute(
        select(Job)
        .where(Job.id == job_id, Job.user_id == user.id)
        .options(selectinload(Job.contacts), selectinload(Job.application))
    ).unique().scalars().first()
    if job is None:
        raise HTTPException(http_status.HTTP_404_NOT_FOUND, "Job not found")
    return job


def _ensure_application(db: Session, job: Job, user: User) -> Application:
    if job.application is not None:
        return job.application
    application = Application(user_id=user.id, job_id=job.id, status="interested")
    db.add(application)
    db.flush()
    job.application = application
    return application


def _transition(db: Session, application: Application, job: Job, new_status: str, note: str = "") -> None:
    old = application.status
    application.status = new_status

    if new_status in APPLIED_STATUSES and application.applied_at is None:
        application.applied_at = utcnow()
    if new_status in {"interested", "shortlisted"}:
        application.applied_at = None

    # Snapshot the first time this becomes a real application.
    if new_status in APPLIED_STATUSES and not application.snapshot:
        application.snapshot = _snapshot(job)

    db.add(
        ApplicationEvent(
            application_id=application.id,
            from_status=old,
            to_status=new_status,
            note=note or f"Status changed from {STATUS_LABELS.get(old, old)} to {STATUS_LABELS.get(new_status, new_status)}",
        )
    )


@router.get("/applications/statuses")
def list_statuses() -> list[dict]:
    return [
        {"value": s, "label": STATUS_LABELS[s], "is_applied": s in APPLIED_STATUSES}
        for s in STATUSES
    ]


@router.post("/jobs/{job_id}/status", response_model=JobOut)
def set_status(
    job_id: int,
    payload: StatusIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> JobOut:
    job = _get_job(db, user, job_id)
    application = _ensure_application(db, job, user)
    _transition(db, application, job, payload.status, payload.note)
    db.commit()
    db.refresh(job)
    return job_to_out(job)


@router.post("/jobs/{job_id}/mark-applied", response_model=JobOut)
def mark_applied(
    job_id: int,
    payload: MarkAppliedIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> JobOut:
    """The one-click 'Mark as Applied' checkbox.

    Ticking it moves the job into Applied Jobs, stamps the application date and
    freezes the link, HR details and referral contacts so the record stays
    complete even if the posting is taken down.
    """
    job = _get_job(db, user, job_id)
    application = _ensure_application(db, job, user)

    if payload.applied:
        if application.status not in APPLIED_STATUSES:
            _transition(db, application, job, "applied", "Marked as applied")
        else:
            application.applied_at = application.applied_at or utcnow()
    else:
        _transition(db, application, job, "interested", "Un-marked as applied")

    db.commit()
    db.refresh(job)
    return job_to_out(job)


@router.patch("/applications/{application_id}", response_model=JobOut)
def patch_application(
    application_id: int,
    payload: ApplicationPatch,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> JobOut:
    application = db.get(Application, application_id)
    if application is None or application.user_id != user.id:
        raise HTTPException(http_status.HTTP_404_NOT_FOUND, "Application not found")
    job = _get_job(db, user, application.job_id)

    data = payload.model_dump(exclude_unset=True)
    if "status" in data and data["status"] and data["status"] != application.status:
        _transition(db, application, job, data["status"])
    if "follow_up_date" in data:
        application.follow_up_date = data["follow_up_date"]
    if "notes" in data and data["notes"] is not None:
        application.notes = data["notes"]
    if "applied_at" in data:
        application.applied_at = data["applied_at"]

    db.commit()
    db.refresh(job)
    return job_to_out(job)


@router.get("/applications/{application_id}/events", response_model=list[ApplicationEventOut])
def application_events(
    application_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> list[ApplicationEventOut]:
    application = db.get(Application, application_id)
    if application is None or application.user_id != user.id:
        raise HTTPException(http_status.HTTP_404_NOT_FOUND, "Application not found")
    return [ApplicationEventOut.model_validate(e) for e in application.events]


@router.delete("/applications/{application_id}", status_code=http_status.HTTP_204_NO_CONTENT)
def delete_application(
    application_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> None:
    application = db.get(Application, application_id)
    if application is None or application.user_id != user.id:
        raise HTTPException(http_status.HTTP_404_NOT_FOUND, "Application not found")
    db.delete(application)
    db.commit()
