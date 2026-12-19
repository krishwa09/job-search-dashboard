"""Pydantic request / response models."""
from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from .models import STATUSES


# --------------------------------------------------------------------------- #
# Auth
# --------------------------------------------------------------------------- #
class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: "UserOut"


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: str
    created_at: datetime


class BootstrapOut(BaseModel):
    has_users: bool
    ai_enabled: bool


# --------------------------------------------------------------------------- #
# Profile
# --------------------------------------------------------------------------- #
class EducationItem(BaseModel):
    degree: str = ""
    field: str = ""
    institution: str = ""
    start_year: str = ""
    end_year: str = ""
    score: str = ""


class CertificationItem(BaseModel):
    name: str = ""
    issuer: str = ""
    year: str = ""
    credential_url: str = ""


class ProjectItem(BaseModel):
    name: str = ""
    tech: list[str] = Field(default_factory=list)
    description: str = ""
    url: str = ""


class ExperienceItem(BaseModel):
    title: str = ""
    company: str = ""
    location: str = ""
    start: str = ""
    end: str = ""
    is_current: bool = False
    bullets: list[str] = Field(default_factory=list)


class LanguageItem(BaseModel):
    name: str = ""
    proficiency: str = ""


class ProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    headline: str
    email: str
    phone: str
    location: str
    linkedin_url: str
    github_url: str
    summary: str
    total_experience_years: float
    skills: list[str]
    target_roles: list[str]
    education: list[dict[str, Any]]
    certifications: list[dict[str, Any]]
    projects: list[dict[str, Any]]
    experience: list[dict[str, Any]]
    languages: list[dict[str, Any]]
    preferred_locations: list[str]
    open_to_remote: bool
    expected_salary_min: float | None
    expected_salary_max: float | None
    salary_currency: str
    notice_period_days: int | None
    search_keywords: list[str]
    source_resume_id: int | None
    updated_at: datetime


class ProfileUpdate(BaseModel):
    """Every field optional - the profile is fully user-editable."""

    full_name: str | None = None
    headline: str | None = None
    email: str | None = None
    phone: str | None = None
    location: str | None = None
    linkedin_url: str | None = None
    github_url: str | None = None
    summary: str | None = None
    total_experience_years: float | None = None
    skills: list[str] | None = None
    target_roles: list[str] | None = None
    education: list[EducationItem] | None = None
    certifications: list[CertificationItem] | None = None
    projects: list[ProjectItem] | None = None
    experience: list[ExperienceItem] | None = None
    languages: list[LanguageItem] | None = None
    preferred_locations: list[str] | None = None
    open_to_remote: bool | None = None
    expected_salary_min: float | None = None
    expected_salary_max: float | None = None
    salary_currency: str | None = None
    notice_period_days: int | None = None
    search_keywords: list[str] | None = None

    @field_validator("total_experience_years")
    @classmethod
    def _sane_years(cls, v: float | None) -> float | None:
        if v is None:
            return v
        return max(0.0, min(60.0, round(float(v), 1)))


# --------------------------------------------------------------------------- #
# Resume
# --------------------------------------------------------------------------- #
class ResumeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    filename: str
    content_type: str
    size_bytes: int
    parser: str
    is_active: bool
    uploaded_at: datetime


class ResumeUploadOut(BaseModel):
    resume: ResumeOut
    profile: ProfileOut
    parser: str
    ai_used: bool
    warnings: list[str] = Field(default_factory=list)
    text_preview: str = ""


# --------------------------------------------------------------------------- #
# Jobs
# --------------------------------------------------------------------------- #
class ContactOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    job_id: int | None
    kind: str
    full_name: str
    designation: str
    company: str
    location: str
    linkedin_url: str
    email: str
    phone: str
    experience_years: float | None
    relevance: str
    relevance_score: int
    source: str
    source_detail: str
    verified: bool
    outreach_status: str
    outreach_notes: str
    contacted_at: datetime | None
    created_at: datetime


class ContactCreate(BaseModel):
    job_id: int | None = None
    kind: Literal["referral", "hr"] = "referral"
    full_name: str = ""
    designation: str = ""
    company: str = ""
    location: str = ""
    linkedin_url: str = ""
    email: str = ""
    phone: str = ""
    experience_years: float | None = None
    relevance: str = ""
    source_detail: str = ""


class ContactUpdate(BaseModel):
    full_name: str | None = None
    designation: str | None = None
    company: str | None = None
    location: str | None = None
    linkedin_url: str | None = None
    email: str | None = None
    phone: str | None = None
    experience_years: float | None = None
    relevance: str | None = None
    kind: Literal["referral", "hr"] | None = None
    outreach_status: str | None = None
    outreach_notes: str | None = None


class ApplicationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    job_id: int
    status: str
    applied_at: datetime | None
    follow_up_date: date | None
    notes: str
    created_at: datetime
    updated_at: datetime


class ApplicationEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    from_status: str
    to_status: str
    note: str
    created_at: datetime


class LinkedInSearchLink(BaseModel):
    label: str
    description: str
    url: str


class JobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    source: str
    source_label: str
    external_id: str
    title: str
    company: str
    company_domain: str
    location: str
    is_remote: bool
    description: str
    description_summary: str
    skills: list[str]
    salary_min: float | None
    salary_max: float | None
    salary_currency: str
    salary_text: str
    experience_min: float | None
    experience_max: float | None
    experience_text: str
    url: str
    apply_url: str
    posted_at: datetime | None
    source_updated_at: datetime | None
    discovered_at: datetime
    duplicate_sources: list[dict[str, Any]]
    match_score: float | None
    match_category: str
    match_breakdown: dict[str, Any]
    match_rationale: str
    matched_skills: list[str]
    missing_skills: list[str]
    scored_at: datetime | None
    link_status: str
    link_checked_at: datetime | None
    contacts_lookup_at: datetime | None
    contacts_lookup_note: str
    is_hidden: bool

    # computed
    days_since_posted: int | None = None
    is_new_today: bool = False
    application: ApplicationOut | None = None
    referral_contacts: list[ContactOut] = Field(default_factory=list)
    hr_contacts: list[ContactOut] = Field(default_factory=list)
    linkedin_search_links: list[LinkedInSearchLink] = Field(default_factory=list)


class JobListOut(BaseModel):
    items: list[JobOut]
    total: int
    page: int
    page_size: int
    pages: int


class JobImportIn(BaseModel):
    url: str
    title: str
    company: str
    location: str = ""
    description: str = ""
    source_label: str = "Imported"
    salary_text: str = ""
    posted_at: datetime | None = None


class BulkImportIn(BaseModel):
    text: str


class BulkImportItem(BaseModel):
    status: Literal["imported", "duplicate", "failed"]
    job_id: int | None = None
    title: str = ""
    company: str = ""
    location: str = ""
    source_label: str = ""
    match_score: float | None = None
    match_category: str = ""
    message: str = ""


class BulkImportOut(BaseModel):
    total: int
    imported: int
    duplicates: int
    failed: int
    items: list[BulkImportItem]


class JobPatch(BaseModel):
    is_hidden: bool | None = None
    company_domain: str | None = None


class DiscoverIn(BaseModel):
    providers: list[str] | None = None
    max_days_old: int = Field(default=30, ge=1, le=365)
    limit_per_provider: int = Field(default=50, ge=5, le=200)
    score_with_ai: bool = False


class DiscoveryRunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    trigger: str
    status: str
    started_at: datetime
    finished_at: datetime | None
    fetched: int
    inserted: int
    duplicates: int
    provider_report: list[dict[str, Any]]
    error: str


# --------------------------------------------------------------------------- #
# Applications
# --------------------------------------------------------------------------- #
class StatusIn(BaseModel):
    status: str
    note: str = ""

    @field_validator("status")
    @classmethod
    def _known_status(cls, v: str) -> str:
        if v not in STATUSES:
            raise ValueError(f"status must be one of: {', '.join(STATUSES)}")
        return v


class ApplicationPatch(BaseModel):
    status: str | None = None
    follow_up_date: date | None = None
    notes: str | None = None
    applied_at: datetime | None = None

    @field_validator("status")
    @classmethod
    def _known_status(cls, v: str | None) -> str | None:
        if v is not None and v not in STATUSES:
            raise ValueError(f"status must be one of: {', '.join(STATUSES)}")
        return v


class MarkAppliedIn(BaseModel):
    applied: bool = True


# --------------------------------------------------------------------------- #
# Dashboard
# --------------------------------------------------------------------------- #
class DashboardOut(BaseModel):
    total_jobs: int
    new_jobs_today: int
    matching_jobs: int
    shortlisted: int
    applications_submitted: int
    referral_contacts: int
    hr_contacts: int
    interviews_scheduled: int

    excellent: int
    good: int
    moderate: int
    low: int

    status_counts: dict[str, int]
    source_counts: dict[str, int]
    recent_runs: list[DiscoveryRunOut]
    profile_ready: bool
    ai_enabled: bool
    active_providers: int
    discovery_sources_note: str
    upcoming_followups: list[dict[str, Any]]
    applications_over_time: list[dict[str, Any]]


# --------------------------------------------------------------------------- #
# Settings
# --------------------------------------------------------------------------- #
class ProviderStatusOut(BaseModel):
    key: str
    label: str
    configured: bool
    enabled: bool
    requires_credentials: bool
    credential_keys: list[str]
    missing_credentials: list[str]
    docs_url: str
    region_note: str
    access_note: str = ""


class SettingsOut(BaseModel):
    values: dict[str, str]
    secrets_set: dict[str, bool]
    providers: list[ProviderStatusOut]
    enrichment: dict[str, bool]
    ai_enabled: bool
    discovery_enabled: bool
    discovery_time: str
    database: str


class SettingsUpdate(BaseModel):
    values: dict[str, str]


TokenOut.model_rebuild()
