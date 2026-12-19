"""LinkedIn referral contacts and HR / recruiter contacts.

Every record here is either returned by a connected data provider or typed in by
the user. Nothing is generated. When a lookup finds nothing, the response says so
and the UI shows "Not Available".
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..models import Contact, Job, User, utcnow
from ..schemas import ContactCreate, ContactOut, ContactUpdate
from ..services import contacts as contacts_service

router = APIRouter(prefix="/api", tags=["contacts"])


def _get_job(db: Session, user: User, job_id: int) -> Job:
    job = db.get(Job, job_id)
    if job is None or job.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Job not found")
    return job


@router.get("/contacts", response_model=list[ContactOut])
def list_contacts(
    kind: str | None = Query(None, pattern="^(referral|hr)$"),
    company: str | None = None,
    search: str | None = None,
    job_id: int | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ContactOut]:
    stmt = select(Contact).where(Contact.user_id == user.id)
    if kind:
        stmt = stmt.where(Contact.kind == kind)
    if company:
        stmt = stmt.where(func.lower(Contact.company).like(f"%{company.lower()}%"))
    if job_id:
        stmt = stmt.where(Contact.job_id == job_id)
    if search:
        like = f"%{search.lower()}%"
        stmt = stmt.where(
            func.lower(Contact.full_name).like(like) | func.lower(Contact.designation).like(like)
        )
    stmt = stmt.order_by(Contact.relevance_score.desc(), Contact.created_at.desc())
    return [ContactOut.model_validate(c) for c in db.execute(stmt).scalars().all()]


@router.get("/jobs/{job_id}/contacts")
def job_contacts(
    job_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> dict:
    job = _get_job(db, user, job_id)
    rows = db.execute(
        select(Contact).where(Contact.user_id == user.id, Contact.job_id == job.id)
    ).scalars().all()
    referrals = sorted((c for c in rows if c.kind == "referral"), key=lambda c: c.relevance_score, reverse=True)
    hr = sorted((c for c in rows if c.kind == "hr"), key=lambda c: c.relevance_score, reverse=True)
    return {
        "referral_contacts": [ContactOut.model_validate(c) for c in referrals],
        "hr_contacts": [ContactOut.model_validate(c) for c in hr],
        "linkedin_search_links": contacts_service.linkedin_search_links(job.company, job.title),
        "lookup_note": job.contacts_lookup_note,
        "lookup_at": job.contacts_lookup_at,
        "enrichment": contacts_service.enrichment_status(db),
    }


@router.post("/jobs/{job_id}/contacts/discover")
def discover_contacts(
    job_id: int,
    limit: int = Query(4, ge=1, le=10),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    job = _get_job(db, user, job_id)
    referrals, hr, note = contacts_service.discover_for_job(db, job, limit=limit)

    existing_keys = {
        (c.linkedin_url or c.email or c.full_name or "").lower().rstrip("/")
        for c in db.execute(
            select(Contact).where(Contact.user_id == user.id, Contact.job_id == job.id)
        ).scalars()
    }

    added = 0
    for person in referrals + hr:
        key = (person.get("linkedin_url") or person.get("email") or person.get("full_name") or "").lower().rstrip("/")
        if not key or key in existing_keys:
            continue
        existing_keys.add(key)
        db.add(
            Contact(
                user_id=user.id,
                job_id=job.id,
                kind=person.get("kind", "referral"),
                full_name=person.get("full_name", ""),
                designation=person.get("designation", ""),
                company=person.get("company") or job.company,
                location=person.get("location", ""),
                linkedin_url=person.get("linkedin_url", ""),
                email=person.get("email", ""),
                phone=person.get("phone", ""),
                experience_years=person.get("experience_years"),
                relevance=person.get("relevance", ""),
                relevance_score=int(person.get("relevance_score") or 0),
                source=person.get("source", "manual"),
                source_detail=person.get("source_detail", ""),
                verified=bool(person.get("verified")),
            )
        )
        added += 1

    job.contacts_lookup_at = utcnow()
    job.contacts_lookup_note = note
    db.commit()

    return {
        "added": added,
        "note": note,
        "enrichment": contacts_service.enrichment_status(db),
        **job_contacts(job_id, user=user, db=db),
    }


@router.post("/contacts", response_model=ContactOut, status_code=status.HTTP_201_CREATED)
def create_contact(
    payload: ContactCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ContactOut:
    if not (payload.full_name.strip() or payload.linkedin_url.strip() or payload.email.strip()):
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "Provide at least a name, a LinkedIn URL or an email address.",
        )
    job = None
    if payload.job_id:
        job = _get_job(db, user, payload.job_id)

    score, reason = contacts_service.score_referral_relevance(
        payload.designation, job.title if job else ""
    )
    contact = Contact(
        user_id=user.id,
        job_id=payload.job_id,
        kind=payload.kind,
        full_name=payload.full_name.strip(),
        designation=payload.designation.strip(),
        company=(payload.company or (job.company if job else "")).strip(),
        location=payload.location.strip(),
        linkedin_url=payload.linkedin_url.strip(),
        email=payload.email.strip(),
        phone=payload.phone.strip(),
        experience_years=payload.experience_years,
        relevance=payload.relevance.strip() or reason,
        relevance_score=score,
        source="manual",
        source_detail=payload.source_detail.strip() or "Added manually",
        verified=True,
    )
    db.add(contact)
    db.commit()
    db.refresh(contact)
    return ContactOut.model_validate(contact)


@router.patch("/contacts/{contact_id}", response_model=ContactOut)
def update_contact(
    contact_id: int,
    payload: ContactUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ContactOut:
    contact = db.get(Contact, contact_id)
    if contact is None or contact.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Contact not found")
    data = payload.model_dump(exclude_unset=True)
    for key, value in data.items():
        if value is not None:
            setattr(contact, key, value)
    if data.get("outreach_status") in {"contacted", "replied", "referred"} and contact.contacted_at is None:
        contact.contacted_at = utcnow()
    db.commit()
    db.refresh(contact)
    return ContactOut.model_validate(contact)


@router.delete("/contacts/{contact_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_contact(
    contact_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> None:
    contact = db.get(Contact, contact_id)
    if contact is None or contact.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Contact not found")
    db.delete(contact)
    db.commit()
