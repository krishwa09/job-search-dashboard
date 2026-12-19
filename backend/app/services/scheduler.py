"""Scheduled daily job discovery."""
from __future__ import annotations

import logging

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from sqlalchemy import select

from ..config import settings
from ..database import SessionLocal
from ..models import Profile, User
from . import discovery

log = logging.getLogger(__name__)
_scheduler: BackgroundScheduler | None = None


def run_daily_discovery() -> None:
    """Discover new jobs for every user who has a usable profile."""
    db = SessionLocal()
    try:
        users = db.execute(select(User)).scalars().all()
        for user in users:
            profile = db.execute(
                select(Profile).where(Profile.user_id == user.id)
            ).scalars().first()
            if profile is None or not (profile.target_roles or profile.search_keywords):
                log.info("Skipping scheduled discovery for user %s: profile not ready", user.id)
                continue
            try:
                run = discovery.run_discovery(
                    db, user, profile, trigger="scheduled", max_days_old=3
                )
                log.info(
                    "Scheduled discovery for user %s: fetched=%s new=%s duplicates=%s",
                    user.id, run.fetched, run.inserted, run.duplicates,
                )
            except Exception:  # pragma: no cover - never kill the scheduler
                log.exception("Scheduled discovery failed for user %s", user.id)
    finally:
        db.close()


def start() -> BackgroundScheduler | None:
    global _scheduler
    if not settings.discovery_enabled:
        log.info("Scheduled discovery disabled (DISCOVERY_ENABLED=false)")
        return None
    if _scheduler is not None:
        return _scheduler

    _scheduler = BackgroundScheduler(timezone="UTC")
    _scheduler.add_job(
        run_daily_discovery,
        CronTrigger(hour=settings.discovery_cron_hour, minute=settings.discovery_cron_minute),
        id="daily_discovery",
        replace_existing=True,
        max_instances=1,
        misfire_grace_time=3600,
    )
    _scheduler.start()
    log.info(
        "Daily discovery scheduled for %02d:%02d",
        settings.discovery_cron_hour, settings.discovery_cron_minute,
    )
    return _scheduler


def shutdown() -> None:
    global _scheduler
    if _scheduler is not None:
        _scheduler.shutdown(wait=False)
        _scheduler = None
