"""Resume upload, parsing and history.

The resume is uploaded once and reused for every future search until replaced.
"""
from __future__ import annotations

import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import UPLOAD_DIR
from ..database import get_db
from ..deps import get_current_user, get_profile
from ..models import Profile, Resume, User
from ..schemas import ProfileOut, ResumeOut, ResumeUploadOut
from ..services import ai
from ..services.documents import UnsupportedDocument, extract_text
from ..services.resume_parser import parse_resume
from .profile import apply_parsed

router = APIRouter(prefix="/api/resume", tags=["resume"])

MAX_BYTES = 10 * 1024 * 1024
ALLOWED_SUFFIXES = {".pdf", ".docx", ".dotx", ".txt"}


@router.get("", response_model=list[ResumeOut])
def list_resumes(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> list[ResumeOut]:
    rows = (
        db.execute(
            select(Resume).where(Resume.user_id == user.id).order_by(Resume.uploaded_at.desc())
        )
        .scalars()
        .all()
    )
    return [ResumeOut.model_validate(r) for r in rows]


@router.get("/active", response_model=ResumeOut | None)
def active_resume(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> ResumeOut | None:
    row = (
        db.execute(
            select(Resume).where(Resume.user_id == user.id, Resume.is_active.is_(True))
        )
        .scalars()
        .first()
    )
    return ResumeOut.model_validate(row) if row else None


@router.post("/upload", response_model=ResumeUploadOut, status_code=status.HTTP_201_CREATED)
async def upload_resume(
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    profile: Profile = Depends(get_profile),
    db: Session = Depends(get_db),
) -> ResumeUploadOut:
    suffix = Path(file.filename or "").suffix.lower()
    if suffix and suffix not in ALLOWED_SUFFIXES:
        raise HTTPException(
            status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            f"Unsupported file type '{suffix}'. Upload a PDF or DOCX resume.",
        )

    data = await file.read()
    if not data:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "The uploaded file is empty")
    if len(data) > MAX_BYTES:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "Resume must be under 10 MB")

    try:
        text = extract_text(file.filename or "", file.content_type or "", data)
    except UnsupportedDocument as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, f"Could not read this file: {exc}"
        ) from exc

    parsed, parser_used = parse_resume(text, db=db)

    stored_name = f"{user.id}_{uuid.uuid4().hex}{suffix or '.bin'}"
    stored_path = UPLOAD_DIR / stored_name
    stored_path.write_bytes(data)

    db.execute(
        select(Resume).where(Resume.user_id == user.id, Resume.is_active.is_(True))
    )
    for previous in db.execute(
        select(Resume).where(Resume.user_id == user.id, Resume.is_active.is_(True))
    ).scalars():
        previous.is_active = False

    resume = Resume(
        user_id=user.id,
        filename=file.filename or stored_name,
        stored_path=str(stored_path),
        content_type=file.content_type or "application/octet-stream",
        size_bytes=len(data),
        raw_text=text,
        parsed=parsed,
        parser=parser_used,
        is_active=True,
    )
    db.add(resume)
    db.commit()
    db.refresh(resume)

    apply_parsed(profile, parsed, resume_id=resume.id)
    db.commit()
    db.refresh(profile)

    warnings: list[str] = []
    if parser_used == "heuristic" and not ai.is_enabled(db):
        warnings.append(
            "Parsed without AI. Add an OpenAI API key in Settings for sharper extraction, "
            "or just correct anything below by hand."
        )
    if not parsed.get("skills"):
        warnings.append("No skills were detected. Add them manually so job matching works.")
    if not parsed.get("target_roles"):
        warnings.append("No target roles were detected. Add at least one so job discovery can run.")
    if not parsed.get("total_experience_years"):
        warnings.append("Total experience could not be determined. Set it manually on My Profile.")

    return ResumeUploadOut(
        resume=ResumeOut.model_validate(resume),
        profile=ProfileOut.model_validate(profile),
        parser=parser_used,
        ai_used=parser_used == "ai",
        warnings=warnings,
        text_preview=text[:1500],
    )


@router.post("/{resume_id}/reparse", response_model=ResumeUploadOut)
def reparse(
    resume_id: int,
    user: User = Depends(get_current_user),
    profile: Profile = Depends(get_profile),
    db: Session = Depends(get_db),
) -> ResumeUploadOut:
    """Re-run extraction on a stored resume, e.g. after adding an AI key."""
    resume = db.get(Resume, resume_id)
    if resume is None or resume.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Resume not found")

    parsed, parser_used = parse_resume(resume.raw_text, db=db)
    resume.parsed = parsed
    resume.parser = parser_used
    apply_parsed(profile, parsed, resume_id=resume.id)
    db.commit()
    db.refresh(profile)
    db.refresh(resume)

    return ResumeUploadOut(
        resume=ResumeOut.model_validate(resume),
        profile=ProfileOut.model_validate(profile),
        parser=parser_used,
        ai_used=parser_used == "ai",
        warnings=[],
        text_preview=resume.raw_text[:1500],
    )


@router.post("/{resume_id}/activate", response_model=ResumeOut)
def activate(
    resume_id: int,
    user: User = Depends(get_current_user),
    profile: Profile = Depends(get_profile),
    db: Session = Depends(get_db),
) -> ResumeOut:
    resume = db.get(Resume, resume_id)
    if resume is None or resume.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Resume not found")
    for other in db.execute(
        select(Resume).where(Resume.user_id == user.id, Resume.is_active.is_(True))
    ).scalars():
        other.is_active = False
    resume.is_active = True
    apply_parsed(profile, resume.parsed or {}, resume_id=resume.id)
    db.commit()
    db.refresh(resume)
    return ResumeOut.model_validate(resume)


@router.get("/{resume_id}/download")
def download(
    resume_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> FileResponse:
    resume = db.get(Resume, resume_id)
    if resume is None or resume.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Resume not found")
    path = Path(resume.stored_path)
    if not path.exists():
        raise HTTPException(status.HTTP_410_GONE, "The stored file is no longer on disk")
    return FileResponse(path, filename=resume.filename, media_type=resume.content_type)


@router.get("/{resume_id}/text")
def resume_text(
    resume_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> dict:
    resume = db.get(Resume, resume_id)
    if resume is None or resume.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Resume not found")
    return {"id": resume.id, "filename": resume.filename, "text": resume.raw_text, "parsed": resume.parsed}


@router.delete("/{resume_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_resume(
    resume_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> None:
    resume = db.get(Resume, resume_id)
    if resume is None or resume.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Resume not found")
    try:
        Path(resume.stored_path).unlink(missing_ok=True)
    except OSError:
        pass
    db.delete(resume)
    db.commit()
