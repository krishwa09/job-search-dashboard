"""The editable professional profile."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user, get_profile
from ..models import Profile, User
from ..schemas import ProfileOut, ProfileUpdate

router = APIRouter(prefix="/api/profile", tags=["profile"])

# Fields that come from the resume (replaced on a new upload)
RESUME_FIELDS = [
    "full_name", "headline", "email", "phone", "location", "linkedin_url",
    "github_url", "summary", "total_experience_years", "skills", "target_roles",
    "education", "certifications", "projects", "experience", "languages",
]
# Fields that are purely the user's preferences (never overwritten by an upload)
PREFERENCE_FIELDS = [
    "preferred_locations", "open_to_remote", "expected_salary_min",
    "expected_salary_max", "salary_currency", "notice_period_days", "search_keywords",
]


def apply_parsed(profile: Profile, parsed: dict, resume_id: int | None = None) -> Profile:
    """Write resume-derived fields onto the profile, keeping user preferences."""
    for field in RESUME_FIELDS:
        if field not in parsed:
            continue
        value = parsed[field]
        if value in (None, "", []):
            continue
        setattr(profile, field, value)

    # Seed preferences only when the user has not set them yet.
    if not profile.preferred_locations:
        seeded = parsed.get("preferred_locations") or ([profile.location] if profile.location else [])
        profile.preferred_locations = [s for s in seeded if s]
    if not profile.search_keywords and parsed.get("search_keywords"):
        profile.search_keywords = parsed["search_keywords"]
    if resume_id is not None:
        profile.source_resume_id = resume_id
    return profile


@router.get("", response_model=ProfileOut)
def read_profile(profile: Profile = Depends(get_profile)) -> ProfileOut:
    return ProfileOut.model_validate(profile)


@router.put("", response_model=ProfileOut)
def update_profile(
    payload: ProfileUpdate,
    profile: Profile = Depends(get_profile),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> ProfileOut:
    data = payload.model_dump(exclude_unset=True)
    for key, value in data.items():
        if value is None and key not in {
            "expected_salary_min", "expected_salary_max", "notice_period_days"
        }:
            continue
        if isinstance(value, list) and value and hasattr(value[0], "model_dump"):
            value = [item.model_dump() for item in value]
        if isinstance(value, list) and key in {"skills", "target_roles", "preferred_locations", "search_keywords"}:
            seen: list[str] = []
            for item in value:
                text = str(item).strip()
                if text and text.lower() not in {s.lower() for s in seen}:
                    seen.append(text)
            value = seen
        setattr(profile, key, value)
    db.commit()
    db.refresh(profile)
    return ProfileOut.model_validate(profile)
