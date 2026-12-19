"""FastAPI application entry point."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .config import settings
from .database import init_db
from .routers import (
    applications,
    auth,
    contacts,
    dashboard,
    export,
    jobs,
    profile,
    resume,
    settings as settings_router,
)
from .services import scheduler

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
)
log = logging.getLogger("jobportal")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    scheduler.start()
    yield
    scheduler.shutdown()


app = FastAPI(
    title="AI Job Search & Application Dashboard",
    description=(
        "Resume-driven job discovery, AI match scoring, referral and recruiter "
        "contact tracking, and one-click application tracking."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

for router in (
    auth.router,
    resume.router,
    profile.router,
    jobs.router,
    applications.router,
    contacts.router,
    dashboard.router,
    settings_router.router,
    export.router,
):
    app.include_router(router)


@app.exception_handler(Exception)
async def unhandled(request: Request, exc: Exception) -> JSONResponse:  # pragma: no cover
    log.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=500,
        content={"detail": "Something went wrong on the server. Check the backend logs."},
    )


@app.get("/api/health", tags=["meta"])
def health() -> dict:
    return {
        "status": "ok",
        "database": "postgresql" if not settings.is_sqlite else "sqlite",
        "scheduled_discovery": settings.discovery_enabled,
    }
