"""Parse job postings pasted as text.

Naukri, LinkedIn, Foundit and Instahyre publish no open job-search API, so the
supported way to get one of their postings in here is to open it yourself and
copy the page. This module turns that pasted text into structured fields, so
importing is a paste rather than a form to fill in.

Input is one or more blocks. A block starts with the posting's URL on its own
line, or blocks are separated by a line of three or more dashes.
"""
from __future__ import annotations

import re

from . import geo

URL_LINE_RE = re.compile(r"^\s*(https?://\S+)\s*$")
SEPARATOR_RE = re.compile(r"^\s*-{3,}\s*$")
URL_ANY_RE = re.compile(r"https?://\S+")

EXPERIENCE_RE = re.compile(
    r"(\d+(?:\.\d+)?)\s*(?:-|to|–)\s*(\d+(?:\.\d+)?)\s*(?:yrs?|years?)"
    r"|(\d+(?:\.\d+)?)\s*\+?\s*(?:yrs?|years?)",
    re.I,
)

# Lines that are page furniture rather than content.
NOISE_RE = re.compile(
    r"^\s*(?:"
    r"save|saved|apply|easy apply|apply now|share|report this job|posted|"
    r"login|register|sign in|home|jobs|back to results|view all|show more|"
    r"\d+\s*(?:applicants?|views?)|be an early applicant|promoted|actively hiring"
    r")\s*$",
    re.I,
)

LABELLED = {
    "title": re.compile(r"^(?:job\s*title|role|position|designation)\s*[:\-]\s*(.+)$", re.I),
    "company": re.compile(r"^(?:company|employer|organisation|organization)\s*[:\-]\s*(.+)$", re.I),
    "location": re.compile(r"^(?:location|job\s*location|place)\s*[:\-]\s*(.+)$", re.I),
    "salary": re.compile(r"^(?:salary|ctc|compensation|package)\s*[:\-]\s*(.+)$", re.I),
    "experience": re.compile(r"^(?:experience|exp)\s*[:\-]\s*(.+)$", re.I),
}

# "Senior SDET at Acme Corp" / "Senior SDET - Acme Corp"
TITLE_AT_COMPANY = re.compile(r"^(.{3,90}?)\s+(?:at|@|\|)\s+(.{2,80})$", re.I)


def split_blocks(raw: str) -> list[str]:
    """Split a paste into one block per posting."""
    if not raw or not raw.strip():
        return []
    lines = raw.replace("\r\n", "\n").replace("\r", "\n").split("\n")

    blocks: list[list[str]] = []
    current: list[str] = []
    for line in lines:
        if SEPARATOR_RE.match(line):
            if any(l.strip() for l in current):
                blocks.append(current)
            current = []
            continue
        # A bare URL line starts a new posting, unless we have nothing yet.
        if URL_LINE_RE.match(line) and any(l.strip() for l in current):
            blocks.append(current)
            current = [line]
            continue
        current.append(line)
    if any(l.strip() for l in current):
        blocks.append(current)
    return ["\n".join(b).strip() for b in blocks if "\n".join(b).strip()]


def _clean_lines(block: str) -> list[str]:
    out = []
    for line in block.split("\n"):
        line = line.strip()
        if not line or NOISE_RE.match(line):
            continue
        out.append(line)
    return out


def _looks_like_location(line: str) -> bool:
    if len(line) > 80:
        return False
    return bool(geo.looks_indian(line) or geo.mentions_other_country(line)
                or re.search(r"\bremote\b|\bhybrid\b|\bwork from home\b", line, re.I))


def parse_block(block: str) -> dict:
    """Extract what we can from one pasted posting."""
    url = ""
    m = URL_ANY_RE.search(block)
    if m:
        url = m.group(0).rstrip(".,);")

    fields: dict[str, str] = {}
    body_lines: list[str] = []

    for line in _clean_lines(block):
        if URL_LINE_RE.match(line):
            continue
        matched = False
        for key, pattern in LABELLED.items():
            lm = pattern.match(line)
            if lm:
                fields.setdefault(key, lm.group(1).strip())
                matched = True
                break
        if not matched:
            body_lines.append(line)

    # Title and company: prefer labels, else read the first lines.
    title = fields.get("title", "")
    company = fields.get("company", "")
    location = fields.get("location", "")

    head = body_lines[:6]
    if not title and head:
        first = head[0]
        am = TITLE_AT_COMPANY.match(first)
        if am:
            title = am.group(1).strip()
            company = company or am.group(2).strip()
        elif len(first) <= 120:
            title = first
    if not company:
        for line in head[1:4]:
            if line == title or _looks_like_location(line):
                continue
            if 2 <= len(line) <= 80 and not line.endswith("."):
                company = line
                break
    if not location:
        for line in head:
            if line in (title, company):
                continue
            if _looks_like_location(line):
                location = line
                break

    # Trim a trailing city list off a company line ("Acme Corp, Bengaluru").
    if company and not location:
        parts = [p.strip() for p in company.split(",")]
        if len(parts) > 1 and geo.looks_indian(parts[-1]):
            location = parts[-1]
            company = ", ".join(parts[:-1]).strip()

    experience_text = fields.get("experience", "")
    if not experience_text:
        em = EXPERIENCE_RE.search(block)
        if em:
            experience_text = em.group(0).strip()

    description = "\n".join(body_lines).strip()

    return {
        "url": url,
        "title": title.strip()[:500],
        "company": company.strip()[:500],
        "location": location.strip()[:500],
        "salary_text": fields.get("salary", "").strip()[:250],
        "experience_text": experience_text[:120],
        "description": description,
    }


def parse(raw: str) -> list[dict]:
    return [parse_block(b) for b in split_blocks(raw)]
