"""SQLAlchemy ORM models."""
from __future__ import annotations

from datetime import date, datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


# --------------------------------------------------------------------------
# Application status vocabulary (spec section 5)
# --------------------------------------------------------------------------
STATUSES = [
    "interested",
    "shortlisted",
    "applied",
    "hr_contacted",
    "referral_requested",
    "assessment",
    "interview_scheduled",
    "rejected",
    "offer_received",
]

# Statuses that mean "I have actually submitted this application"
APPLIED_STATUSES = {
    "applied",
    "hr_contacted",
    "referral_requested",
    "assessment",
    "interview_scheduled",
    "rejected",
    "offer_received",
}


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    resumes: Mapped[list["Resume"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    profile: Mapped["Profile | None"] = relationship(back_populates="user", uselist=False, cascade="all, delete-orphan")


class Resume(Base):
    __tablename__ = "resumes"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    filename: Mapped[str] = mapped_column(String(512))
    stored_path: Mapped[str] = mapped_column(String(1024))
    content_type: Mapped[str] = mapped_column(String(128))
    size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    raw_text: Mapped[str] = mapped_column(Text, default="")
    parsed: Mapped[dict] = mapped_column(JSON, default=dict)
    parser: Mapped[str] = mapped_column(String(32), default="heuristic")  # ai | heuristic
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    user: Mapped[User] = relationship(back_populates="resumes")


class Profile(Base):
    """The editable professional profile. Every field here is user-overridable."""

    __tablename__ = "profiles"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, index=True)
    source_resume_id: Mapped[int | None] = mapped_column(ForeignKey("resumes.id", ondelete="SET NULL"), nullable=True)

    full_name: Mapped[str] = mapped_column(String(255), default="")
    headline: Mapped[str] = mapped_column(String(512), default="")
    email: Mapped[str] = mapped_column(String(255), default="")
    phone: Mapped[str] = mapped_column(String(64), default="")
    location: Mapped[str] = mapped_column(String(255), default="")
    linkedin_url: Mapped[str] = mapped_column(String(512), default="")
    github_url: Mapped[str] = mapped_column(String(512), default="")
    summary: Mapped[str] = mapped_column(Text, default="")

    total_experience_years: Mapped[float] = mapped_column(Float, default=0.0)

    # All list/dict fields are JSON so the profile stays fully editable.
    skills: Mapped[list] = mapped_column(JSON, default=list)            # ["Java", "Playwright", ...]
    target_roles: Mapped[list] = mapped_column(JSON, default=list)      # ["SDET", ...]
    education: Mapped[list] = mapped_column(JSON, default=list)         # [{degree, field, institution, year, score}]
    certifications: Mapped[list] = mapped_column(JSON, default=list)    # [{name, issuer, year}]
    projects: Mapped[list] = mapped_column(JSON, default=list)          # [{name, tech, description}]
    experience: Mapped[list] = mapped_column(JSON, default=list)        # [{title, company, start, end, location, bullets}]
    languages: Mapped[list] = mapped_column(JSON, default=list)

    preferred_locations: Mapped[list] = mapped_column(JSON, default=list)
    open_to_remote: Mapped[bool] = mapped_column(Boolean, default=True)
    expected_salary_min: Mapped[float | None] = mapped_column(Float, nullable=True)
    expected_salary_max: Mapped[float | None] = mapped_column(Float, nullable=True)
    salary_currency: Mapped[str] = mapped_column(String(8), default="INR")
    notice_period_days: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # free-form keywords appended to provider searches
    search_keywords: Mapped[list] = mapped_column(JSON, default=list)

    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    user: Mapped[User] = relationship(back_populates="profile")


class Job(Base):
    __tablename__ = "jobs"
    __table_args__ = (
        UniqueConstraint("user_id", "fingerprint", name="uq_job_user_fingerprint"),
        Index("ix_job_user_posted", "user_id", "posted_at"),
        Index("ix_job_user_score", "user_id", "match_score"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)

    source: Mapped[str] = mapped_column(String(64), index=True)       # adzuna | jooble | naukri | ...
    source_label: Mapped[str] = mapped_column(String(64), default="")  # "Adzuna", "Naukri", ...
    external_id: Mapped[str] = mapped_column(String(255), default="")

    title: Mapped[str] = mapped_column(String(512))
    company: Mapped[str] = mapped_column(String(512), default="")
    company_domain: Mapped[str] = mapped_column(String(255), default="")
    location: Mapped[str] = mapped_column(String(512), default="")
    is_remote: Mapped[bool] = mapped_column(Boolean, default=False)

    description: Mapped[str] = mapped_column(Text, default="")
    description_summary: Mapped[str] = mapped_column(Text, default="")
    skills: Mapped[list] = mapped_column(JSON, default=list)

    salary_min: Mapped[float | None] = mapped_column(Float, nullable=True)
    salary_max: Mapped[float | None] = mapped_column(Float, nullable=True)
    salary_currency: Mapped[str] = mapped_column(String(8), default="")
    salary_text: Mapped[str] = mapped_column(String(255), default="")

    experience_min: Mapped[float | None] = mapped_column(Float, nullable=True)
    experience_max: Mapped[float | None] = mapped_column(Float, nullable=True)
    experience_text: Mapped[str] = mapped_column(String(128), default="")

    url: Mapped[str] = mapped_column(Text, default="")        # canonical posting
    apply_url: Mapped[str] = mapped_column(Text, default="")  # direct apply link

    posted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    source_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    discovered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)

    fingerprint: Mapped[str] = mapped_column(String(64), index=True)
    duplicate_of_id: Mapped[int | None] = mapped_column(ForeignKey("jobs.id", ondelete="SET NULL"), nullable=True)
    duplicate_sources: Mapped[list] = mapped_column(JSON, default=list)  # other portals carrying the same job

    match_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    match_category: Mapped[str] = mapped_column(String(32), default="")
    match_breakdown: Mapped[dict] = mapped_column(JSON, default=dict)
    match_rationale: Mapped[str] = mapped_column(Text, default="")
    matched_skills: Mapped[list] = mapped_column(JSON, default=list)
    missing_skills: Mapped[list] = mapped_column(JSON, default=list)
    scored_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    link_status: Mapped[str] = mapped_column(String(32), default="unchecked")  # ok | expired | unreachable
    link_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    contacts_lookup_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    contacts_lookup_note: Mapped[str] = mapped_column(Text, default="")

    is_hidden: Mapped[bool] = mapped_column(Boolean, default=False)
    raw: Mapped[dict] = mapped_column(JSON, default=dict)

    application: Mapped["Application | None"] = relationship(
        back_populates="job", uselist=False, cascade="all, delete-orphan"
    )
    contacts: Mapped[list["Contact"]] = relationship(
        back_populates="job", cascade="all, delete-orphan"
    )


class Application(Base):
    __tablename__ = "applications"
    __table_args__ = (UniqueConstraint("job_id", name="uq_application_job"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), index=True)

    status: Mapped[str] = mapped_column(String(32), default="interested", index=True)
    applied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    follow_up_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    notes: Mapped[str] = mapped_column(Text, default="")

    # Snapshot taken at the moment of applying so history survives even if the
    # upstream posting disappears (spec 5.4 / 5.5 / 5.6).
    snapshot: Mapped[dict] = mapped_column(JSON, default=dict)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    job: Mapped[Job] = relationship(back_populates="application")
    events: Mapped[list["ApplicationEvent"]] = relationship(
        back_populates="application", cascade="all, delete-orphan", order_by="ApplicationEvent.created_at"
    )


class ApplicationEvent(Base):
    __tablename__ = "application_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    application_id: Mapped[int] = mapped_column(ForeignKey("applications.id", ondelete="CASCADE"), index=True)
    from_status: Mapped[str] = mapped_column(String(32), default="")
    to_status: Mapped[str] = mapped_column(String(32), default="")
    note: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    application: Mapped[Application] = relationship(back_populates="events")


class Contact(Base):
    """A referral contact or recruiter/HR contact.

    `source` records where each field came from. `verified` is False unless the
    record came from a provider that confirmed it, or the user entered it.
    Nothing in this table is ever generated by a language model.
    """

    __tablename__ = "contacts"
    __table_args__ = (Index("ix_contact_user_kind", "user_id", "kind"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    job_id: Mapped[int | None] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), nullable=True, index=True)

    kind: Mapped[str] = mapped_column(String(16), default="referral")  # referral | hr
    full_name: Mapped[str] = mapped_column(String(255), default="")
    designation: Mapped[str] = mapped_column(String(255), default="")
    company: Mapped[str] = mapped_column(String(255), default="")
    location: Mapped[str] = mapped_column(String(255), default="")
    linkedin_url: Mapped[str] = mapped_column(Text, default="")
    email: Mapped[str] = mapped_column(String(255), default="")
    phone: Mapped[str] = mapped_column(String(64), default="")
    experience_years: Mapped[float | None] = mapped_column(Float, nullable=True)
    relevance: Mapped[str] = mapped_column(Text, default="")
    relevance_score: Mapped[int] = mapped_column(Integer, default=0)

    source: Mapped[str] = mapped_column(String(64), default="manual")  # manual | hunter | pdl | proxycurl | portal
    source_detail: Mapped[str] = mapped_column(Text, default="")
    verified: Mapped[bool] = mapped_column(Boolean, default=False)

    outreach_status: Mapped[str] = mapped_column(String(32), default="not_contacted")
    outreach_notes: Mapped[str] = mapped_column(Text, default="")
    contacted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    job: Mapped[Job | None] = relationship(back_populates="contacts")


class DiscoveryRun(Base):
    __tablename__ = "discovery_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    trigger: Mapped[str] = mapped_column(String(32), default="manual")  # manual | scheduled
    status: Mapped[str] = mapped_column(String(32), default="running")
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    fetched: Mapped[int] = mapped_column(Integer, default=0)
    inserted: Mapped[int] = mapped_column(Integer, default=0)
    duplicates: Mapped[int] = mapped_column(Integer, default=0)
    provider_report: Mapped[list] = mapped_column(JSON, default=list)
    error: Mapped[str] = mapped_column(Text, default="")


class AppSetting(Base):
    """Runtime-editable settings (provider API keys, discovery preferences)."""

    __tablename__ = "app_settings"

    key: Mapped[str] = mapped_column(String(128), primary_key=True)
    value: Mapped[str] = mapped_column(Text, default="")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
