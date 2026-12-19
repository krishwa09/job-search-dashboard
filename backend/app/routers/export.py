"""CSV / Excel export."""
from __future__ import annotations

import csv
import io
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..database import get_db
from ..deps import get_current_user
from ..models import Application, Contact, Job, User
from ..routers.applications import STATUS_LABELS

router = APIRouter(prefix="/api/export", tags=["export"])

NA = "Not Available"


def _fmt_dt(value: datetime | None) -> str:
    return value.strftime("%Y-%m-%d") if value else ""


def _days_since(value: datetime | None) -> str:
    """Works whether the driver returned an aware or a naive datetime."""
    if not value:
        return ""
    aware = value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    return str(max(0, (datetime.now(timezone.utc) - aware).days))


def _salary(job: Job) -> str:
    if job.salary_min or job.salary_max:
        cur = job.salary_currency or ""
        lo = f"{job.salary_min:,.0f}" if job.salary_min else ""
        hi = f"{job.salary_max:,.0f}" if job.salary_max else ""
        return f"{cur} {lo}{' - ' if lo and hi else ''}{hi}".strip()
    return job.salary_text or NA


def _contacts_cell(job: Job, kind: str, field: str) -> str:
    values = [
        getattr(c, field) for c in (job.contacts or []) if c.kind == kind and getattr(c, field)
    ]
    return " | ".join(values) if values else NA


def _referrals_cell(job: Job) -> str:
    rows = sorted(
        (c for c in (job.contacts or []) if c.kind == "referral"),
        key=lambda c: c.relevance_score,
        reverse=True,
    )
    if not rows:
        return NA
    return " | ".join(
        f"{c.full_name or NA} ({c.designation or NA}) {c.linkedin_url or NA}" for c in rows[:4]
    )


JOB_HEADERS = [
    "Job ID", "Title", "Company", "Location", "Remote", "Source", "Job URL", "Apply URL",
    "Posted On", "Days Since Posted", "Last Updated", "Salary", "Experience Required",
    "Required Skills", "Match Score", "Match Category", "Matched Skills", "Missing Skills",
    "Match Rationale", "Also Listed On", "Link Status", "Status",
    "Referral Contacts", "HR Name", "HR Designation", "HR Email", "HR Phone", "HR LinkedIn",
    "Summary",
]


def _job_row(job: Job) -> list:
    app = job.application
    hr = [c for c in (job.contacts or []) if c.kind == "hr"]
    hr0 = hr[0] if hr else None
    days = _days_since(job.posted_at)
    return [
        job.id, job.title, job.company, job.location or NA, "Yes" if job.is_remote else "No",
        job.source_label or job.source, job.url or NA, job.apply_url or job.url or NA,
        _fmt_dt(job.posted_at) or NA, days or NA, _fmt_dt(job.source_updated_at) or NA,
        _salary(job), job.experience_text or NA,
        ", ".join(job.skills or []) or NA,
        f"{job.match_score:.0f}" if job.match_score is not None else NA,
        job.match_category or NA,
        ", ".join(job.matched_skills or []) or NA,
        ", ".join(job.missing_skills or []) or NA,
        job.match_rationale or NA,
        ", ".join(s.get("label", s.get("source", "")) for s in (job.duplicate_sources or [])) or "",
        job.link_status,
        STATUS_LABELS.get(app.status, app.status) if app else "Not tracked",
        _referrals_cell(job),
        (hr0.full_name if hr0 and hr0.full_name else NA),
        (hr0.designation if hr0 and hr0.designation else NA),
        _contacts_cell(job, "hr", "email"),
        _contacts_cell(job, "hr", "phone"),
        _contacts_cell(job, "hr", "linkedin_url"),
        job.description_summary or NA,
    ]


APPLICATION_HEADERS = [
    "Application ID", "Company", "Job Title", "Date Applied", "Original Opening Date",
    "Days Since Opening", "Current Status", "Follow-up Date", "Job Application Link",
    "Source", "Location", "Salary", "Match Score",
    "LinkedIn Referral Contacts", "HR Name", "HR Email", "HR Contact Number",
    "Personal Notes", "First Tracked",
]


def _application_row(app: Application, job: Job) -> list:
    hr = [c for c in (job.contacts or []) if c.kind == "hr"]
    hr0 = hr[0] if hr else None
    days = _days_since(job.posted_at)
    return [
        app.id, job.company, job.title, _fmt_dt(app.applied_at) or NA,
        _fmt_dt(job.posted_at) or NA, days or NA,
        STATUS_LABELS.get(app.status, app.status),
        app.follow_up_date.isoformat() if app.follow_up_date else NA,
        job.apply_url or job.url or NA, job.source_label or job.source,
        job.location or NA, _salary(job),
        f"{job.match_score:.0f}" if job.match_score is not None else NA,
        _referrals_cell(job),
        (hr0.full_name if hr0 and hr0.full_name else NA),
        _contacts_cell(job, "hr", "email"),
        _contacts_cell(job, "hr", "phone"),
        app.notes or "", _fmt_dt(app.created_at),
    ]


CONTACT_HEADERS = [
    "Contact ID", "Type", "Full Name", "Designation", "Company", "Location",
    "LinkedIn Profile", "Email", "Phone", "Experience (years)", "Referral Relevance",
    "Relevance Score", "Source of Contact Information", "Verified", "Outreach Status",
    "Notes", "Linked Job", "Added On",
]


def _contact_row(contact: Contact, job_title: str) -> list:
    return [
        contact.id, "HR / Recruiter" if contact.kind == "hr" else "Referral",
        contact.full_name or NA, contact.designation or NA, contact.company or NA,
        contact.location or NA, contact.linkedin_url or NA, contact.email or NA,
        contact.phone or NA,
        contact.experience_years if contact.experience_years is not None else NA,
        contact.relevance or NA, contact.relevance_score,
        contact.source_detail or contact.source, "Yes" if contact.verified else "No",
        contact.outreach_status, contact.outreach_notes or "", job_title or "",
        _fmt_dt(contact.created_at),
    ]


def _csv_response(headers: list[str], rows: list[list], filename: str) -> StreamingResponse:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(headers)
    writer.writerows(rows)
    buffer.seek(0)
    return StreamingResponse(
        iter([buffer.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def _xlsx_response(sheets: dict[str, tuple[list[str], list[list]]], filename: str) -> StreamingResponse:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    wb = Workbook()
    wb.remove(wb.active)
    head_fill = PatternFill("solid", fgColor="1E293B")
    head_font = Font(color="FFFFFF", bold=True)

    for sheet_name, (headers, rows) in sheets.items():
        ws = wb.create_sheet(sheet_name[:31])
        ws.append(headers)
        for cell in ws[1]:
            cell.fill = head_fill
            cell.font = head_font
            cell.alignment = Alignment(vertical="center")
        for row in rows:
            ws.append(row)
        ws.freeze_panes = "A2"
        for idx, header in enumerate(headers, start=1):
            longest = max([len(str(header))] + [len(str(r[idx - 1])) for r in rows[:300]] or [10])
            ws.column_dimensions[get_column_letter(idx)].width = min(55, max(12, longest + 2))
        ws.auto_filter.ref = ws.dimensions

    stream = io.BytesIO()
    wb.save(stream)
    stream.seek(0)
    return StreamingResponse(
        stream,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def _load_jobs(db: Session, user: User, applied_only: bool) -> list[Job]:
    stmt = (
        select(Job)
        .where(Job.user_id == user.id)
        .options(selectinload(Job.contacts), selectinload(Job.application))
        .order_by(Job.match_score.desc().nullslast())
    )
    if applied_only:
        stmt = stmt.join(Application, Application.job_id == Job.id).where(
            Application.applied_at.is_not(None)
        ).order_by(Application.applied_at.desc())
    return list(db.execute(stmt).unique().scalars().all())


@router.get("/jobs")
def export_jobs(
    fmt: str = Query("csv", pattern="^(csv|xlsx)$"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    jobs = _load_jobs(db, user, applied_only=False)
    rows = [_job_row(j) for j in jobs]
    stamp = datetime.now().strftime("%Y%m%d")
    if fmt == "xlsx":
        return _xlsx_response({"Jobs": (JOB_HEADERS, rows)}, f"jobs_{stamp}.xlsx")
    return _csv_response(JOB_HEADERS, rows, f"jobs_{stamp}.csv")


@router.get("/applications")
def export_applications(
    fmt: str = Query("csv", pattern="^(csv|xlsx)$"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    jobs = _load_jobs(db, user, applied_only=True)
    rows = [_application_row(j.application, j) for j in jobs if j.application]
    stamp = datetime.now().strftime("%Y%m%d")
    if fmt == "xlsx":
        return _xlsx_response({"Applications": (APPLICATION_HEADERS, rows)}, f"applications_{stamp}.xlsx")
    return _csv_response(APPLICATION_HEADERS, rows, f"applications_{stamp}.csv")


@router.get("/contacts")
def export_contacts(
    fmt: str = Query("csv", pattern="^(csv|xlsx)$"),
    kind: str | None = Query(None, pattern="^(referral|hr)$"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(Contact).where(Contact.user_id == user.id)
    if kind:
        stmt = stmt.where(Contact.kind == kind)
    contacts = list(db.execute(stmt.order_by(Contact.company, Contact.relevance_score.desc())).scalars().all())
    titles = {
        job_id: title
        for job_id, title in db.execute(select(Job.id, Job.title).where(Job.user_id == user.id)).all()
    }
    rows = [_contact_row(c, titles.get(c.job_id or 0, "")) for c in contacts]
    stamp = datetime.now().strftime("%Y%m%d")
    if fmt == "xlsx":
        return _xlsx_response({"Contacts": (CONTACT_HEADERS, rows)}, f"contacts_{stamp}.xlsx")
    return _csv_response(CONTACT_HEADERS, rows, f"contacts_{stamp}.csv")


@router.get("/all")
def export_all(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """One workbook with jobs, applications and contacts."""
    all_jobs = _load_jobs(db, user, applied_only=False)
    applied = [j for j in all_jobs if j.application and j.application.applied_at]
    contacts = list(
        db.execute(
            select(Contact).where(Contact.user_id == user.id).order_by(Contact.company)
        ).scalars().all()
    )
    titles = {j.id: j.title for j in all_jobs}
    sheets = {
        "Jobs": (JOB_HEADERS, [_job_row(j) for j in all_jobs]),
        "Applications": (APPLICATION_HEADERS, [_application_row(j.application, j) for j in applied]),
        "Contacts": (CONTACT_HEADERS, [_contact_row(c, titles.get(c.job_id or 0, "")) for c in contacts]),
    }
    stamp = datetime.now().strftime("%Y%m%d")
    return _xlsx_response(sheets, f"job_search_export_{stamp}.xlsx")
