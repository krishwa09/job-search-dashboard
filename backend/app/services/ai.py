"""Thin OpenAI-compatible chat client.

Optional: when no API key is configured every caller falls back to the
deterministic code path, so the application is fully functional without it.
"""
from __future__ import annotations

import json
import logging

import httpx
from sqlalchemy.orm import Session

from ..config import settings
from . import settings_store

log = logging.getLogger(__name__)


def api_key(db: Session | None = None) -> str:
    if db is not None:
        return settings_store.get(db, "OPENAI_API_KEY", settings.openai_api_key)
    return settings.openai_api_key


def model_name(db: Session | None = None) -> str:
    if db is not None:
        return settings_store.get(db, "OPENAI_MODEL", settings.openai_model)
    return settings.openai_model


def is_enabled(db: Session | None = None) -> bool:
    return bool(api_key(db))


def chat_json(
    system: str,
    user: str,
    db: Session | None = None,
    max_tokens: int = 4000,
    temperature: float = 0.1,
) -> dict | None:
    """Call the chat completions endpoint and parse a JSON object reply.

    Returns None on any failure so callers can fall back gracefully.
    """
    key = api_key(db)
    if not key:
        return None

    payload = {
        "model": model_name(db),
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "temperature": temperature,
        "max_tokens": max_tokens,
        "response_format": {"type": "json_object"},
    }
    try:
        with httpx.Client(timeout=120.0) as client:
            resp = client.post(
                f"{settings.openai_base_url}/chat/completions",
                headers={
                    "Authorization": f"Bearer {key}",
                    "Content-Type": "application/json",
                },
                json=payload,
            )
        if resp.status_code >= 400:
            log.warning("AI request failed %s: %s", resp.status_code, resp.text[:400])
            return None
        content = resp.json()["choices"][0]["message"]["content"]
        return json.loads(content)
    except Exception as exc:  # pragma: no cover - network dependent
        log.warning("AI request error: %s", exc)
        return None
