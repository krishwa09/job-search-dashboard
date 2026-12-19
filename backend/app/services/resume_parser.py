"""Resume -> structured professional profile.

Two paths:
  * AI path       - used when an OpenAI-compatible key is configured.
  * Heuristic path - always available, no network, no key. Also used to fill in
                     anything the AI path left blank.

Nothing about any particular job role, skill set or employer is hardcoded; the
profile is built entirely from the uploaded document.
"""
from __future__ import annotations

import calendar
import re
from datetime import date

from sqlalchemy.orm import Session

from . import ai
from .skills import ALL_CANONICAL, ROLE_FAMILIES, canonicalize, extract_skills, role_family

# --------------------------------------------------------------------------- #
# Regexes
# --------------------------------------------------------------------------- #
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE_RE = re.compile(r"(?:\+?\d{1,3}[\s-]?)?(?:\(?\d{2,5}\)?[\s-]?)?\d{3,5}[\s-]?\d{4}")
LINKEDIN_RE = re.compile(r"(?:https?://)?(?:[\w.]*\.)?linkedin\.com/(?:in|pub)/[\w\-%/]+", re.I)
GITHUB_RE = re.compile(r"(?:https?://)?(?:www\.)?github\.com/[\w\-.]+", re.I)
YEARS_RE = re.compile(r"(\d{1,2}(?:\.\d)?)\s*\+?\s*(?:years?|yrs?)[\s\w]{0,20}?experience", re.I)
YEARS_RE_ALT = re.compile(r"experience\s*(?:of|:)?\s*(\d{1,2}(?:\.\d)?)\s*\+?\s*(?:years?|yrs?)", re.I)

MONTHS = {m.lower(): i for i, m in enumerate(calendar.month_abbr) if m}
MONTHS.update({m.lower(): i for i, m in enumerate(calendar.month_name) if m})
MONTH_PAT = "|".join(sorted(MONTHS.keys(), key=len, reverse=True))
DATE_RANGE_RE = re.compile(
    rf"(?P<s_mon>{MONTH_PAT})?\.?\s*(?P<s_year>(?:19|20)\d{{2}})\s*"
    rf"(?:-|–|—|to|until)\s*"
    rf"(?P<e>(?:present|current|till date|now)|(?:(?P<e_mon>{MONTH_PAT})?\.?\s*(?P<e_year>(?:19|20)\d{{2}})))",
    re.I,
)

# Two-column resume layouts (dates and scores right-aligned) extract with the
# right-hand value wrapped onto the NEXT line as a lone bullet, e.g.
#     "Software Test Engineer - SalesCode.ai  Gurgaon, India"
#     "- Nov 2024 - Present"
# This matches those orphan fragments so they can be folded back up.
ORPHAN_FRAGMENT_RE = re.compile(
    r"^[\-•*▪◦·]\s*(?:"
    r"(?:[A-Z][a-z]{2}\.?\s*)?(?:19|20)\d{2}\s*(?:-|–|—|to)\s*"
    r"(?:present|current|till date|now|(?:[A-Z][a-z]{2}\.?\s*)?(?:19|20)\d{2})"
    r"|(?:cgpa|gpa|percentage|score)[\s:]*[\d./%]+"
    r"|\d{1,3}(?:\.\d+)?\s*%"
    r")\s*$",
    re.I,
)

SKILL_CATEGORY_TAIL = (
    r"(?:skills?|tools?|languages?|technolog(?:y|ies)|frameworks?|databases?|"
    r"platforms?|automation|performance|process(?:es)?|fundamentals?|data|testing|"
    r"expertise|competenc(?:y|ies)|stack|others?|methodolog(?:y|ies)|concepts?|"
    r"librar(?:y|ies)|cloud|devops|systems?|practices?|knowledge|management)"
)
SKILL_CATEGORY_LABEL_RE = re.compile(rf"^(?:[A-Za-z][\w/&+.\-]*\s+){{0,4}}?{SKILL_CATEGORY_TAIL}\s+", re.I)
PURE_CATEGORY_RE = re.compile(rf"^(?:[A-Za-z][\w/&+.\-]*\s+){{0,3}}?{SKILL_CATEGORY_TAIL}$", re.I)

# Fragments that survive splitting but are never a skill on their own - mostly
# line-wrap debris ("Apache" from "Apache JMeter") and connective words.
STOP_SKILL_TOKENS = {
    "api", "apis", "apache", "and", "or", "etc", "others", "other", "various",
    "including", "include", "such", "with", "using", "good", "strong", "basic",
    "excellent", "working", "hands", "hands on", "exposure", "familiar",
    "proficient", "experience", "experienced", "advanced", "intermediate",
    "beginner", "awareness", "understanding", "plus", "preferred", "etc.",
}


def rejoin_wrapped_lines(text: str) -> str:
    """Fold right-aligned fragments back onto the line they belong to."""
    out: list[str] = []
    for raw in text.splitlines():
        if ORPHAN_FRAGMENT_RE.match(raw.strip()) and out and out[-1].strip():
            fragment = re.sub(r"^[\-•*▪◦·]\s*", "", raw.strip())
            out[-1] = f"{out[-1].rstrip()} {fragment}"
            continue
        out.append(raw)
    return "\n".join(out)


SECTION_PATTERNS: dict[str, list[str]] = {
    "summary": ["summary", "professional summary", "profile", "objective", "about", "career objective"],
    "experience": [
        "experience", "work experience", "professional experience", "employment",
        "employment history", "work history", "career history", "professional background",
    ],
    "skills": [
        "skills", "technical skills", "core competencies", "technical expertise",
        "key skills", "competencies", "technologies", "tech stack", "skill set",
    ],
    "projects": ["projects", "personal projects", "key projects", "academic projects", "portfolio"],
    "education": ["education", "academics", "academic qualifications", "educational qualifications", "qualifications"],
    "certifications": ["certifications", "certificates", "licenses", "courses", "training", "accomplishments"],
    "languages": ["languages", "language proficiency", "languages known"],
    "awards": ["awards", "achievements", "honors", "honours", "recognition"],
    "publications": ["publications", "papers"],
    "interests": ["interests", "hobbies", "activities"],
}

DEGREE_PATTERNS = [
    (r"\b(ph\.?d|doctorate)\b", "PhD", 5),
    (r"\b(m\.?tech|m\.?e\b|master of engineering|master of technology)\b", "M.Tech", 4),
    (r"\b(m\.?s\.?c|master of science|m\.?s\b)\b", "M.S.", 4),
    (r"\b(mba|master of business)\b", "MBA", 4),
    (r"\b(m\.?c\.?a)\b", "MCA", 4),
    (r"\b(m\.?com)\b", "M.Com", 4),
    (r"\b(m\.?a\b|master of arts)\b", "M.A.", 4),
    (r"\bmaster'?s?\b", "Master's", 4),
    (r"\b(b\.?tech|bachelor of technology)\b", "B.Tech", 3),
    (r"\b(b\.?e\b|bachelor of engineering)\b", "B.E.", 3),
    (r"\b(b\.?s\.?c|bachelor of science|b\.?s\b)\b", "B.Sc.", 3),
    (r"\b(b\.?c\.?a)\b", "BCA", 3),
    (r"\b(b\.?com)\b", "B.Com", 3),
    (r"\b(b\.?a\b|bachelor of arts)\b", "B.A.", 3),
    (r"\bbachelor'?s?\b", "Bachelor's", 3),
    (r"\b(diploma|polytechnic)\b", "Diploma", 2),
    (r"\b(12th|higher secondary|intermediate|senior secondary|hsc)\b", "12th", 1),
    (r"\b(10th|secondary|ssc|matriculation)\b", "10th", 1),
]

EDU_LEVELS = {"10th": 1, "12th": 1, "Diploma": 2, "Bachelor's": 3, "B.Tech": 3, "B.E.": 3,
              "B.Sc.": 3, "BCA": 3, "B.Com": 3, "B.A.": 3, "Master's": 4, "M.Tech": 4,
              "M.S.": 4, "MBA": 4, "MCA": 4, "M.Com": 4, "M.A.": 4, "PhD": 5}

INDIAN_CITIES = [
    "bengaluru", "bangalore", "hyderabad", "pune", "chennai", "mumbai", "delhi",
    "new delhi", "gurgaon", "gurugram", "noida", "kolkata", "ahmedabad", "jaipur",
    "chandigarh", "indore", "kochi", "coimbatore", "thiruvananthapuram", "mysore",
    "nagpur", "lucknow", "bhubaneswar", "vadodara", "surat", "mohali", "rajpura",
]


# --------------------------------------------------------------------------- #
# Section splitting
# --------------------------------------------------------------------------- #
def _is_heading(line: str) -> str | None:
    stripped = line.strip().strip(":").strip()
    if not stripped or len(stripped) > 48:
        return None
    normalized = re.sub(r"[^a-z\s/&]", "", stripped.lower()).strip()
    normalized = re.sub(r"\s+", " ", normalized)
    if not normalized:
        return None
    looks_like_heading = (
        stripped.isupper()
        or stripped.istitle()
        or len(stripped.split()) <= 4
    )
    if not looks_like_heading:
        return None
    for key, names in SECTION_PATTERNS.items():
        if normalized in names:
            return key
    for key, names in SECTION_PATTERNS.items():
        for n in names:
            if normalized.startswith(n) and len(normalized) <= len(n) + 14:
                return key
    return None


def split_sections(text: str) -> dict[str, str]:
    lines = text.splitlines()
    sections: dict[str, list[str]] = {"_header": []}
    current = "_header"
    for line in lines:
        heading = _is_heading(line)
        if heading:
            current = heading
            sections.setdefault(current, [])
            continue
        sections.setdefault(current, []).append(line)
    return {k: "\n".join(v).strip() for k, v in sections.items()}


# --------------------------------------------------------------------------- #
# Field extraction helpers
# --------------------------------------------------------------------------- #
def _extract_name(header: str, text: str) -> str:
    for raw in header.splitlines()[:6]:
        line = raw.strip()
        if not line or len(line) > 60:
            continue
        if any(ch.isdigit() for ch in line) or "@" in line or "http" in line.lower():
            continue
        if "|" in line or "•" in line:
            continue
        words = line.split()
        if not 1 < len(words) <= 5:
            continue
        if line.isupper() or line.istitle() or all(w[:1].isupper() for w in words if w):
            return " ".join(w.capitalize() if w.isupper() else w for w in words)
    m = EMAIL_RE.search(text)
    if m:
        local = m.group(0).split("@")[0]
        parts = re.split(r"[._-]", local)
        parts = [p for p in parts if p.isalpha() and len(p) > 1]
        if parts:
            return " ".join(p.capitalize() for p in parts[:3])
    return ""


def _extract_phone(text: str) -> str:
    head = text[:1200]
    for m in PHONE_RE.finditer(head):
        candidate = m.group(0).strip()
        digits = re.sub(r"\D", "", candidate)
        if 10 <= len(digits) <= 13 and not re.match(r"^(19|20)\d{2}$", digits[:4] if len(digits) == 4 else ""):
            # avoid picking up year ranges / CGPA
            context = head[max(0, m.start() - 12): m.start()].lower()
            if any(w in context for w in ("cgpa", "gpa", "score", "%")):
                continue
            return candidate
    return ""


def _extract_location(text: str) -> str:
    head = "\n".join(text.splitlines()[:8]).lower()
    for city in INDIAN_CITIES:
        if re.search(rf"\b{re.escape(city)}\b", head):
            pretty = city.title()
            return f"{pretty}, India"
    m = re.search(r"\n\s*([A-Z][a-zA-Z]+(?:\s[A-Z][a-zA-Z]+)?),\s*([A-Z][a-zA-Z]+)\s*(?:\||\n)", text[:900])
    if m:
        return f"{m.group(1)}, {m.group(2)}"
    return ""


def _parse_date_ranges(block: str) -> list[tuple[date, date, bool]]:
    out: list[tuple[date, date, bool]] = []
    today = date.today()
    for m in DATE_RANGE_RE.finditer(block):
        s_year = int(m.group("s_year"))
        s_mon = MONTHS.get((m.group("s_mon") or "").lower(), 1)
        end_raw = (m.group("e") or "").lower()
        ongoing = any(w in end_raw for w in ("present", "current", "till date", "now"))
        if ongoing:
            e_year, e_mon = today.year, today.month
        else:
            if not m.group("e_year"):
                continue
            e_year = int(m.group("e_year"))
            e_mon = MONTHS.get((m.group("e_mon") or "").lower(), 12)
        try:
            start = date(s_year, s_mon, 1)
            end = date(e_year, e_mon, 1)
        except ValueError:
            continue
        if end < start or start.year < 1960 or end > date(today.year + 1, 12, 1):
            continue
        out.append((start, end, ongoing))
    return out


def _months_between(start: date, end: date) -> int:
    return max(0, (end.year - start.year) * 12 + (end.month - start.month))


def _merge_months(ranges: list[tuple[date, date, bool]]) -> int:
    if not ranges:
        return 0
    spans = sorted(((s, e) for s, e, _ in ranges), key=lambda r: r[0])
    merged: list[list[date]] = [list(spans[0])]
    for s, e in spans[1:]:
        if s <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], e)
        else:
            merged.append([s, e])
    return sum(_months_between(s, e) for s, e in merged)


def _split_company_location(value: str) -> tuple[str, str]:
    """"Acme Corp  Gurgaon, India" -> ("Acme Corp", "Gurgaon, India")."""
    for city in INDIAN_CITIES:
        m = re.search(rf"(.*?)[\s,]{{1,4}}({re.escape(city)}\b.*)$", value, re.I)
        if m and m.group(1).strip():
            return m.group(1).strip(" ,-–—"), m.group(2).strip(" ,-–—")
    m = re.match(r"^(.*?)\s{2,}(.+)$", value)
    if m:
        return m.group(1).strip(), m.group(2).strip()
    return value, ""


def _parse_experience(block: str, full_text: str) -> list[dict]:
    if not block:
        return []
    entries: list[dict] = []
    current: dict | None = None
    for raw in block.splitlines():
        line = raw.strip()
        if not line:
            continue
        is_bullet = bool(re.match(r"^[\-•*▪◦·]\s*", line))
        has_range = bool(DATE_RANGE_RE.search(line))
        if not is_bullet and (has_range or re.search(r"\s[—–-]\s", line)) and len(line) < 180:
            if current:
                entries.append(current)
            dates = _parse_date_ranges(line)
            title_part = DATE_RANGE_RE.sub("", line)
            title_part = re.sub(r"\s*[|•]\s*", " | ", title_part).strip(" |-–—,")
            chunks = [c.strip() for c in re.split(r"\s+[—–]\s+|\s+\|\s+|\s+at\s+", title_part) if c.strip()]
            title = chunks[0] if chunks else title_part
            company = chunks[1] if len(chunks) > 1 else ""
            location = chunks[2] if len(chunks) > 2 else ""
            if company and not location:
                company, location = _split_company_location(company)
            current = {
                "title": title[:160],
                "company": company[:160],
                "location": location[:120],
                "start": dates[0][0].isoformat() if dates else "",
                "end": "" if (dates and dates[0][2]) else (dates[0][1].isoformat() if dates else ""),
                "is_current": bool(dates and dates[0][2]),
                "bullets": [],
            }
        elif current is not None:
            cleaned = re.sub(r"^[\-•*▪◦·]\s*", "", line)
            if cleaned:
                current["bullets"].append(cleaned[:500])
        else:
            continue
    if current:
        entries.append(current)
    return [e for e in entries if e.get("title")][:12]


def _parse_education(block: str) -> list[dict]:
    if not block:
        return []
    out: list[dict] = []
    for raw in block.splitlines():
        line = raw.strip()
        if len(line) < 6:
            continue
        degree = ""
        for pattern, label, _ in DEGREE_PATTERNS:
            if re.search(pattern, line, re.I):
                degree = label
                break
        years = re.findall(r"(?:19|20)\d{2}", line)
        score = ""
        sm = re.search(r"(?:cgpa|gpa|percentage|score)[\s:]*([\d.]+\s*(?:/\s*\d+)?%?)", line, re.I)
        if sm:
            score = sm.group(1).strip()
        else:
            pm = re.search(r"\b(\d{2}(?:\.\d+)?)\s*%", line)
            if pm:
                score = f"{pm.group(1)}%"
        if not degree and not years:
            continue
        institution = ""
        im = re.search(r"(?:—|–|-|,|at)\s*([A-Z][\w.&'\- ]{3,60}(?:University|College|Institute|School|Academy|IIT|NIT|IIIT)[\w.&'\- ]{0,30})", line)
        if im:
            institution = im.group(1).strip()
        else:
            im2 = re.search(r"([A-Z][\w.&'\- ]{3,60}(?:University|College|Institute|School|Academy))", line)
            if im2:
                institution = im2.group(1).strip()
        field = ""
        fm = re.search(r"(?:in|,)\s*(computer science[\w\s&]*|information technology|electronics[\w\s&]*|mechanical[\w\s]*|civil[\w\s]*|electrical[\w\s]*|data science|mathematics|physics|chemistry|commerce|business[\w\s]*)", line, re.I)
        if fm:
            field = fm.group(1).strip().title()[:80]
        out.append({
            "degree": degree or line.split("—")[0].strip()[:80],
            "field": field,
            "institution": institution[:120],
            "start_year": years[0] if len(years) > 1 else "",
            "end_year": years[-1] if years else "",
            "score": score,
        })
    return out[:8]


def _resolve_skill_token(token: str) -> list[str]:
    """Turn one comma-separated fragment into zero or more real skills.

    Skill tables in PDFs lose their column gap, so a row renders as
    "Languages and Data Java, SQL, MySQL" and the first fragment arrives as
    "Languages and Data Java". Rather than guessing where the category label
    ends, every fragment is validated against the taxonomy and only the skills
    actually found inside it are kept.
    """
    token = canonicalize(token)
    if not token or len(token) > 60 or token.lower().startswith(("http", "www")):
        return []
    if not re.search(r"[A-Za-z]", token):
        return []
    if token.lower() in STOP_SKILL_TOKENS:
        return []

    # 1. The fragment is itself a known skill.
    if token.lower() in {k.lower() for k in ALL_CANONICAL}:
        return [token]

    # 2. The fragment contains known skills (category label glued to a skill).
    inner = extract_skills(token, limit=4)
    if inner:
        return inner

    # 3. Nothing recognised: drop bare category labels, strip a leading label,
    #    and keep what is left only if it still looks like a skill name.
    if PURE_CATEGORY_RE.match(token):
        return []
    stripped = SKILL_CATEGORY_LABEL_RE.sub("", token).strip()
    candidate = stripped or token
    if PURE_CATEGORY_RE.match(candidate):
        return []
    if candidate.lower() in STOP_SKILL_TOKENS:
        return []
    if len(candidate.split()) <= 3 and 1 < len(candidate) <= 40:
        return [candidate]
    return []


def _parse_skills_section(block: str) -> list[str]:
    if not block:
        return []
    found: list[str] = []
    for raw in block.splitlines():
        line = raw.strip()
        if not line:
            continue
        line = re.sub(r"^[\-•*▪◦·]\s*", "", line)
        if ":" in line:
            line = line.split(":", 1)[1]
        for token in re.split(r"[,;|]|\s+and\s+|\s•\s", line):
            found.extend(_resolve_skill_token(token.strip().strip(".")))
    seen: dict[str, None] = {}
    for item in found:
        if item and item not in seen:
            seen[item] = None
    return list(seen.keys())[:90]


def _parse_certifications(block: str) -> list[dict]:
    if not block:
        return []
    out = []
    for raw in block.splitlines():
        line = re.sub(r"^[\-•*▪◦·]\s*", "", raw.strip())
        if len(line) < 4 or len(line) > 160:
            continue
        year = ""
        ym = re.search(r"((?:19|20)\d{2})", line)
        if ym:
            year = ym.group(1)
        issuer = ""
        im = re.search(r"[—–\-|]\s*([A-Z][\w.&' ]{2,50})", line)
        if im:
            issuer = im.group(1).strip()
        out.append({"name": re.split(r"\s*[—–|]\s*", line)[0][:120], "issuer": issuer, "year": year})
    return out[:12]


def _parse_projects(block: str) -> list[dict]:
    if not block:
        return []
    projects: list[dict] = []
    current: dict | None = None
    for raw in block.splitlines():
        line = raw.strip()
        if not line:
            continue
        is_bullet = bool(re.match(r"^[\-•*▪◦·]\s*", line))
        if not is_bullet and len(line) < 160 and (re.search(r"\s[—–]\s", line) or line.istitle() or line.isupper()):
            if current:
                projects.append(current)
            parts = re.split(r"\s+[—–]\s+", line, maxsplit=1)
            current = {
                "name": parts[0].strip()[:140],
                "tech": [canonicalize(t) for t in re.split(r"[,/]", parts[1])][:14] if len(parts) > 1 else [],
                "description": "",
            }
        elif current is not None:
            cleaned = re.sub(r"^[\-•*▪◦·]\s*", "", line)
            current["description"] = (current["description"] + " " + cleaned).strip()[:900]
    if current:
        projects.append(current)
    for p in projects:
        if not p["tech"]:
            p["tech"] = extract_skills(p["description"], limit=10)
    return projects[:10]


def _parse_languages(block: str) -> list[dict]:
    if not block:
        return []
    out = []
    for token in re.split(r"[|\n,]", block):
        token = token.strip().strip("•-").strip()
        if not token or len(token) > 70:
            continue
        parts = re.split(r"\s*[—–:-]\s*", token, maxsplit=1)
        out.append({"name": parts[0].strip()[:40], "proficiency": parts[1].strip()[:60] if len(parts) > 1 else ""})
    return [l for l in out if l["name"]][:8]


def _derive_target_roles(headline: str, experience: list[dict], text: str) -> list[str]:
    roles: list[str] = []

    def add(value: str) -> None:
        v = re.sub(r"\s+", " ", value).strip(" -–—|,")
        if 2 < len(v) <= 60 and v.lower() not in {r.lower() for r in roles}:
            roles.append(v)

    for part in re.split(r"[|/,]", headline or ""):
        part = part.strip()
        if part and role_family(part):
            add(part)
    for entry in experience[:3]:
        title = entry.get("title", "")
        if title and role_family(title):
            add(title)
    m = re.search(r"looking for (?:an?\s+)?([\w\s/]{3,50}?)\s+(?:role|position|opportunit)", text, re.I)
    if m:
        add(m.group(1).strip())
    if not roles:
        for raw in (text or "").splitlines()[:10]:
            if role_family(raw):
                add(raw.strip())
                break
    # expand with the closest family labels so searches are not one-title-narrow
    fams = {f for r in roles if (f := role_family(r))}
    for fam in fams:
        for canonical in ROLE_FAMILIES.get(fam, [])[:4]:
            add(canonical.title())
    return roles[:10]


def _total_experience(text: str, experience: list[dict], exp_block: str) -> float:
    for pattern in (YEARS_RE, YEARS_RE_ALT):
        m = pattern.search(text)
        if m:
            try:
                val = float(m.group(1))
                if 0 < val < 50:
                    return round(val, 1)
            except ValueError:
                pass
    ranges = _parse_date_ranges(exp_block or "")
    if ranges:
        months = _merge_months(ranges)
        if months:
            return round(months / 12.0, 1)
    return 0.0


# --------------------------------------------------------------------------- #
# Public API
# --------------------------------------------------------------------------- #
def parse_heuristic(text: str) -> dict:
    text = rejoin_wrapped_lines(text)
    sections = split_sections(text)
    header = sections.get("_header", "") or text[:600]

    email = (EMAIL_RE.search(text) or [None]) and (EMAIL_RE.search(text).group(0) if EMAIL_RE.search(text) else "")
    linkedin_m = LINKEDIN_RE.search(text)
    github_m = GITHUB_RE.search(text)

    headline = ""
    for raw in header.splitlines()[1:6]:
        line = raw.strip()
        if not line or "@" in line or "http" in line.lower():
            continue
        if any(ch.isdigit() for ch in line):
            continue
        if 3 < len(line) <= 90 and role_family(line):
            headline = line
            break

    exp_block = sections.get("experience", "")
    experience = _parse_experience(exp_block, text)

    skills = _parse_skills_section(sections.get("skills", ""))
    detected = extract_skills(text)
    merged: list[str] = []
    for s in skills + detected:
        if s and s not in merged:
            merged.append(s)

    summary = sections.get("summary", "").strip()
    if not summary:
        summary = " ".join(header.splitlines()[-3:]).strip()

    return {
        "full_name": _extract_name(header, text),
        "headline": headline,
        "email": email or "",
        "phone": _extract_phone(text),
        "location": _extract_location(text),
        "linkedin_url": ("https://" + linkedin_m.group(0).lstrip("https://").lstrip("http://")) if linkedin_m else "",
        "github_url": ("https://" + github_m.group(0).lstrip("https://").lstrip("http://")) if github_m else "",
        "summary": summary[:2000],
        "total_experience_years": _total_experience(text, experience, exp_block),
        "skills": merged[:90],
        "target_roles": _derive_target_roles(headline, experience, text),
        "experience": experience,
        "education": _parse_education(sections.get("education", "")),
        "certifications": _parse_certifications(sections.get("certifications", "")),
        "projects": _parse_projects(sections.get("projects", "")),
        "languages": _parse_languages(sections.get("languages", "")),
        "preferred_locations": [l for l in [_extract_location(text)] if l],
        "search_keywords": [],
    }


AI_SYSTEM = """You are a precise resume parsing engine. You extract only what is
literally present in the resume text. You never invent employers, dates, skills,
degrees or contact details. If something is absent, use an empty string or an
empty list. Respond with a single JSON object and nothing else."""

AI_TEMPLATE = """Extract a structured professional profile from the resume below.

Return JSON with EXACTLY this shape:
{{
  "full_name": "", "headline": "", "email": "", "phone": "", "location": "",
  "linkedin_url": "", "github_url": "", "summary": "",
  "total_experience_years": 0.0,
  "skills": ["canonical skill names, most important first"],
  "target_roles": ["job titles this person should realistically be searching for, based on actual experience"],
  "experience": [{{"title":"","company":"","location":"","start":"YYYY-MM","end":"YYYY-MM or empty if current","is_current":false,"bullets":[""]}}],
  "education": [{{"degree":"","field":"","institution":"","start_year":"","end_year":"","score":""}}],
  "certifications": [{{"name":"","issuer":"","year":""}}],
  "projects": [{{"name":"","tech":[""],"description":""}}],
  "languages": [{{"name":"","proficiency":""}}],
  "preferred_locations": ["only locations actually stated in the resume"],
  "search_keywords": ["5-10 short phrases that would find matching jobs on a job board"]
}}

Rules:
- total_experience_years: compute from employment dates; exclude internships shorter than 3 months unless they are the only experience.
- target_roles: derive from real responsibilities, not just the printed job title. Include adjacent titles the person is qualified for.
- Do not include a skill unless the resume mentions it.

RESUME TEXT:
---
{text}
---"""


def parse_with_ai(text: str, db: Session | None = None) -> dict | None:
    if not ai.is_enabled(db):
        return None
    payload = AI_TEMPLATE.format(text=text[:24000])
    result = ai.chat_json(AI_SYSTEM, payload, db=db, max_tokens=4000)
    if not isinstance(result, dict) or not result.get("skills") and not result.get("experience"):
        return None
    return result


def _coerce(parsed: dict, fallback: dict) -> dict:
    """Merge AI output over the heuristic output, filling any gaps."""
    out = dict(fallback)
    for key, value in (parsed or {}).items():
        if key not in fallback:
            continue
        if isinstance(value, str) and value.strip():
            out[key] = value.strip()
        elif isinstance(value, (int, float)) and value:
            out[key] = value
        elif isinstance(value, list) and value:
            out[key] = value
        elif isinstance(value, bool):
            out[key] = value
    # normalise skills through the taxonomy
    skills: list[str] = []
    for s in out.get("skills", []) or []:
        canon = canonicalize(s if isinstance(s, str) else str(s))
        if canon and canon not in skills:
            skills.append(canon)
    out["skills"] = skills[:90]
    try:
        out["total_experience_years"] = round(float(out.get("total_experience_years") or 0), 1)
    except (TypeError, ValueError):
        out["total_experience_years"] = fallback.get("total_experience_years", 0.0)
    if not out.get("target_roles"):
        out["target_roles"] = fallback.get("target_roles", [])
    return out


def parse_resume(text: str, db: Session | None = None) -> tuple[dict, str]:
    """Returns (profile_dict, parser_used)."""
    heuristic = parse_heuristic(text)
    ai_result = parse_with_ai(text, db=db)
    if ai_result:
        return _coerce(ai_result, heuristic), "ai"
    return heuristic, "heuristic"


def highest_education_level(education: list[dict]) -> int:
    best = 0
    for entry in education or []:
        label = (entry.get("degree") or "")
        for pattern, name, level in DEGREE_PATTERNS:
            if re.search(pattern, label, re.I):
                best = max(best, level)
                break
        else:
            best = max(best, EDU_LEVELS.get(label, 0))
    return best
