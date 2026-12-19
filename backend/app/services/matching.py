"""AI job matching: score a job out of 100 against the user's profile.

Scoring is deterministic and explainable by default. When an OpenAI-compatible
key is configured the deterministic score is blended 50/50 with a model read of
the full job description, and the model supplies the plain-English rationale.

The score always reflects the *job description*, never just the job title.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from . import ai
from .resume_parser import DEGREE_PATTERNS, highest_education_level
from .skills import extract_skills, related, role_family

# --------------------------------------------------------------------------- #
# Weights (renormalised across whatever is actually evaluable for a given job)
# --------------------------------------------------------------------------- #
WEIGHTS = {
    "skills": 0.38,
    "experience": 0.20,
    "role": 0.17,
    "education": 0.08,
    "location": 0.11,
    "salary": 0.06,
}

FAMILY_ADJACENCY: dict[str, set[str]] = {
    "sdet": {"software", "devops", "backend", "support"},
    "software": {"backend", "frontend", "fullstack", "sdet", "mobile", "data"},
    "backend": {"software", "fullstack", "devops", "data"},
    "frontend": {"software", "fullstack", "mobile"},
    "fullstack": {"frontend", "backend", "software"},
    "devops": {"backend", "software", "sdet", "security"},
    "data": {"backend", "software"},
    "mobile": {"frontend", "software"},
    "security": {"devops", "sdet"},
    "product": {"support"},
    "support": {"sdet", "product"},
}

# Words that appear in almost every job title and therefore carry no signal
# about whether two roles are actually the same kind of work.
GENERIC_TITLE_TOKENS = {
    "the", "and", "for", "with", "our", "job", "role", "new", "sr", "jr",
    "engineer", "engineering", "developer", "development", "senior", "junior",
    "lead", "staff", "principal", "associate", "assistant", "specialist",
    "consultant", "manager", "intern", "trainee", "executive", "officer",
    "professional", "expert", "analyst", "member", "technical", "technology",
    "software", "remote", "hybrid", "contract", "fulltime", "full", "time",
    "years", "exp", "experience", "hiring", "urgent", "immediate", "joiner",
}

CATEGORIES = [
    (90, "Excellent Match"),
    (75, "Good Match"),
    (60, "Moderate Match"),
    (0, "Low Match"),
]

REMOTE_RE = re.compile(r"\b(remote|work from home|wfh|anywhere|distributed team)\b", re.I)
HYBRID_RE = re.compile(r"\bhybrid\b", re.I)

EXP_PATTERNS = [
    re.compile(r"(\d{1,2})\s*(?:\+|plus)?\s*(?:-|–|to)\s*(\d{1,2})\s*\+?\s*(?:years?|yrs?)", re.I),
    re.compile(r"(?:minimum|min\.?|at least|atleast|over)\s*(\d{1,2})\s*\+?\s*(?:years?|yrs?)", re.I),
    re.compile(r"(\d{1,2})\s*\+\s*(?:years?|yrs?)", re.I),
    re.compile(r"(\d{1,2})\s*(?:years?|yrs?)\s*(?:of\s*)?(?:relevant\s*|hands[- ]on\s*|professional\s*)?experience", re.I),
]

LAKH_RE = re.compile(r"(?:₹|rs\.?|inr)?\s*(\d{1,3}(?:\.\d{1,2})?)\s*(?:-|–|to)\s*(\d{1,3}(?:\.\d{1,2})?)\s*(?:lpa|lakhs?|lacs?|l\b)", re.I)
LAKH_SINGLE_RE = re.compile(r"(?:₹|rs\.?|inr)\s*(\d{1,3}(?:\.\d{1,2})?)\s*(?:lpa|lakhs?|lacs?)", re.I)


def category_for(score: float) -> str:
    for threshold, label in CATEGORIES:
        if score >= threshold:
            return label
    return "Low Match"


# --------------------------------------------------------------------------- #
# Requirement extraction from the job description
# --------------------------------------------------------------------------- #
def parse_experience_requirement(text: str) -> tuple[float | None, float | None, str]:
    if not text:
        return None, None, ""
    window = text[:8000]
    m = EXP_PATTERNS[0].search(window)
    if m:
        lo, hi = float(m.group(1)), float(m.group(2))
        if 0 <= lo <= hi <= 40:
            return lo, hi, m.group(0).strip()
    for pattern in EXP_PATTERNS[1:]:
        m = pattern.search(window)
        if m:
            lo = float(m.group(1))
            if 0 <= lo <= 40:
                return lo, None, m.group(0).strip()
    if re.search(r"\b(fresher|entry[- ]level|graduate trainee|0\s*-\s*1\s*year)\b", window, re.I):
        return 0.0, 1.0, "Entry level"
    return None, None, ""


def parse_salary_from_text(text: str) -> tuple[float | None, float | None, str]:
    """Pull an INR salary range out of free text. Returns annual amounts."""
    if not text:
        return None, None, ""
    m = LAKH_RE.search(text)
    if m:
        lo, hi = float(m.group(1)) * 100_000, float(m.group(2)) * 100_000
        if lo <= hi and hi < 100_000_000:
            return lo, hi, m.group(0).strip()
    m = LAKH_SINGLE_RE.search(text)
    if m:
        val = float(m.group(1)) * 100_000
        return val, val, m.group(0).strip()
    return None, None, ""


def parse_education_requirement(text: str) -> int:
    """Highest degree level the posting asks for; 0 when it does not say."""
    if not text:
        return 0
    window = text[:8000]
    if not re.search(r"\b(degree|bachelor|master|b\.?tech|b\.?e\b|m\.?tech|mca|bca|phd|graduat)", window, re.I):
        return 0
    found: list[int] = []
    for pattern, _label, level in DEGREE_PATTERNS:
        if re.search(pattern, window, re.I):
            found.append(level)
    if not found:
        return 0
    # Postings routinely say "Bachelor's required, Master's preferred" or
    # "B.Tech / M.Tech". The floor is what actually gates the application, so
    # take the lowest *degree-level* qualification mentioned.
    degree_levels = [lvl for lvl in found if lvl >= 3]
    best = min(degree_levels) if degree_levels else max(found)
    if re.search(r"\bor equivalent (?:practical )?experience\b", window, re.I):
        best = max(0, best - 1)
    return best


def required_skills(title: str, description: str) -> list[str]:
    """Skills the posting actually asks for, drawn from the whole description."""
    combined = f"{title}\n{description}"
    skills = extract_skills(combined, limit=40)
    # Skills named in an explicit requirements block carry more signal; surface them first.
    block = ""
    m = re.search(
        r"(?:requirements|qualifications|must[- ]have|skills required|what you.{0,12}ll need|you should have)"
        r"\s*:?\s*(.{0,2500})",
        description,
        re.I | re.S,
    )
    if m:
        block = m.group(1)
    priority = extract_skills(block, limit=25) if block else []
    ordered = priority + [s for s in skills if s not in priority]
    return ordered[:30]


# --------------------------------------------------------------------------- #
# Component scorers  ->  (score 0..1, detail) or None when not evaluable
# --------------------------------------------------------------------------- #
def _score_skills(
    profile_skills: list[str], jd_skills: list[str], description: str = "",
) -> tuple[float, dict] | None:
    have = {s.lower() for s in profile_skills}

    if not jd_skills:
        # The description names no technology this vocabulary recognises. That is
        # not "unknown" - for a technical profile it is a strong negative signal,
        # so the component stays evaluated instead of being renormalised away
        # (which used to let a non-technical posting score 100%).
        if not profile_skills:
            return None
        haystack = description.lower()
        present = [s for s in profile_skills if s.lower() in haystack]
        if not present:
            return 0.08, {
                "matched": [], "adjacent": [], "missing": [], "coverage": 0,
                "note": "The description names none of your skills",
            }
        return min(0.55, 0.2 + 0.07 * len(present)), {
            "matched": present[:10], "adjacent": [], "missing": [],
            "coverage": 0,
            "note": "No recognised tech stack in the description; matched on wording only",
        }

    matched, adjacent, missing = [], [], []
    for skill in jd_skills:
        if skill.lower() in have:
            matched.append(skill)
        elif any(r.lower() in have for r in related(skill)):
            adjacent.append(skill)
        else:
            missing.append(skill)
    credit = len(matched) + 0.5 * len(adjacent)
    raw = credit / len(jd_skills)
    # A posting listing 30 technologies rarely expects all of them; give a mild
    # curve so strong-but-not-total overlap is not punished into a Low Match.
    curved = min(1.0, raw ** 0.78)
    # A description that names only one or two technologies is thin evidence -
    # matching "Slack" alone is not a 100% skills fit. Shrink toward a low prior
    # in proportion to how much the posting actually specified.
    confidence = min(1.0, len(jd_skills) / 5.0)
    score = curved * confidence + 0.1 * (1.0 - confidence)
    return score, {
        "matched": matched,
        "adjacent": adjacent,
        "missing": missing,
        "coverage": round(raw * 100),
        "named_in_posting": len(jd_skills),
        "note": (
            f"Matched {len(matched)} of {len(jd_skills)} technologies named"
            + ("; the posting names very few, so this carries less weight" if confidence < 1 else "")
        ),
    }


def _score_experience(years: float, req_min: float | None, req_max: float | None) -> tuple[float, dict] | None:
    if req_min is None:
        return None
    detail = {"required_min": req_min, "required_max": req_max, "profile_years": years}
    if years >= req_min:
        if req_max is not None and years > req_max + 3:
            return 0.72, {**detail, "note": "Above the stated band - may be seen as overqualified"}
        return 1.0, {**detail, "note": "Meets the stated experience requirement"}
    gap = req_min - years
    if gap <= 0.5:
        return 0.9, {**detail, "note": "Marginally below the stated minimum"}
    if req_min <= 0:
        return 1.0, {**detail, "note": "No minimum stated"}
    ratio = max(0.0, years / req_min)
    return round(max(0.1, ratio ** 0.8), 3), {
        **detail,
        "note": f"{gap:.1f} years short of the stated minimum",
    }


def _score_role(job_title: str, description: str, target_roles: list[str], past_titles: list[str]) -> tuple[float, dict] | None:
    if not job_title:
        return None
    job_fam = role_family(job_title) or role_family(description[:1200])
    mine = {f for t in (target_roles + past_titles) if (f := role_family(t))}
    detail = {"job_family": job_fam or "unclassified", "profile_families": sorted(mine)}

    def tokens(value: str) -> set[str]:
        return {
            w for w in re.split(r"[^a-z0-9]+", value.lower())
            if len(w) > 2 and w not in GENERIC_TITLE_TOKENS
        }

    jt = tokens(job_title)
    overlap = 0.0
    for target in target_roles:
        tt = tokens(target)
        # A bare seniority//noun collision ("Engineer") is not a role match, so
        # generic words are stripped from both sides before comparing.
        if tt and jt:
            overlap = max(overlap, len(jt & tt) / len(tt))

    if job_fam and job_fam in mine:
        return max(0.85, min(1.0, 0.85 + 0.15 * overlap)), {**detail, "note": "Same role family"}
    if job_fam and mine and (FAMILY_ADJACENCY.get(job_fam, set()) & mine):
        return max(0.55, min(0.8, 0.55 + 0.25 * overlap)), {**detail, "note": "Adjacent role family"}
    if overlap >= 0.5:
        return 0.6, {**detail, "note": "Title overlaps your target roles"}
    if job_fam is None:
        # Only genuinely unknown when we cannot classify EITHER side.
        if not mine:
            return None
        return 0.2, {**detail, "note": "This title does not match the kind of work you do"}
    return round(0.2 + 0.3 * overlap, 3), {**detail, "note": "Different role family"}


def _score_education(profile_education: list[dict], required_level: int) -> tuple[float, dict] | None:
    if required_level <= 0:
        return None
    mine = highest_education_level(profile_education)
    detail = {"required_level": required_level, "profile_level": mine}
    if mine == 0:
        return 0.5, {**detail, "note": "No degree found on the resume"}
    if mine >= required_level:
        return 1.0, {**detail, "note": "Meets the education requirement"}
    if required_level - mine == 1:
        return 0.6, {**detail, "note": "One level below the stated requirement"}
    return 0.25, {**detail, "note": "Below the stated education requirement"}


def _score_location(
    job_location: str, is_remote: bool, description: str,
    preferred: list[str], open_to_remote: bool, home: str,
) -> tuple[float, dict] | None:
    remote = is_remote or bool(REMOTE_RE.search(f"{job_location} {description[:1500]}"))
    hybrid = bool(HYBRID_RE.search(f"{job_location} {description[:1500]}"))
    detail = {"job_location": job_location, "remote": remote, "hybrid": hybrid}

    if remote and open_to_remote:
        return 1.0, {**detail, "note": "Remote and you are open to remote"}
    if not job_location:
        return None

    wanted = [p for p in (preferred or []) if p.strip()]
    if home and home not in wanted:
        wanted = wanted + [home]
    if not wanted:
        return None

    jl = job_location.lower()
    aliases = {"gurgaon": "gurugram", "gurugram": "gurgaon", "bangalore": "bengaluru",
               "bengaluru": "bangalore", "bombay": "mumbai", "mumbai": "bombay",
               "delhi": "new delhi", "new delhi": "delhi", "trivandrum": "thiruvananthapuram"}
    ncr = {"delhi", "new delhi", "gurgaon", "gurugram", "noida", "faridabad", "ghaziabad", "ncr"}

    for pref in wanted:
        for part in re.split(r"[,/]", pref.lower()):
            part = part.strip()
            if len(part) < 3 or part in {"india"}:
                continue
            if part in jl or aliases.get(part, "\0") in jl:
                return 1.0, {**detail, "note": f"Matches your preferred location ({pref})"}

    pref_tokens = {t.strip() for p in wanted for t in re.split(r"[,/]", p.lower())}
    if (pref_tokens & ncr) and any(c in jl for c in ncr):
        return 0.92, {**detail, "note": "Within the Delhi NCR region"}
    if hybrid:
        return 0.45, {**detail, "note": "Hybrid role in a different city"}
    return 0.2, {**detail, "note": "Outside your preferred locations"}


def _score_salary(
    job_min: float | None, job_max: float | None,
    expected_min: float | None, expected_max: float | None,
) -> tuple[float, dict] | None:
    if expected_min is None and expected_max is None:
        return None
    if job_min is None and job_max is None:
        return None
    target = expected_min if expected_min is not None else expected_max
    offer_top = job_max if job_max is not None else job_min
    offer_bottom = job_min if job_min is not None else job_max
    detail = {"job_min": job_min, "job_max": job_max, "expected_min": expected_min}
    if offer_top is None or target is None:
        return None
    if offer_bottom is not None and offer_bottom >= target:
        return 1.0, {**detail, "note": "Entire range meets your expectation"}
    if offer_top >= target:
        return 0.85, {**detail, "note": "Top of the range meets your expectation"}
    if offer_top >= target * 0.85:
        return 0.55, {**detail, "note": "Slightly below your expectation"}
    return 0.2, {**detail, "note": "Below your expectation"}


# --------------------------------------------------------------------------- #
# Public scoring
# --------------------------------------------------------------------------- #
def score_job_deterministic(job, profile) -> dict:
    description = job.description or ""
    title = job.title or ""

    jd_skills = job.skills or required_skills(title, description)
    req_min, req_max, exp_text = parse_experience_requirement(description or title)
    if req_min is None and (job.experience_min is not None):
        req_min, req_max = job.experience_min, job.experience_max

    job_min, job_max = job.salary_min, job.salary_max
    if job_min is None and job_max is None:
        job_min, job_max, _ = parse_salary_from_text(f"{job.salary_text} {description[:3000]}")

    components: dict[str, dict] = {}
    weighted_sum = 0.0
    weight_total = 0.0

    def add(name: str, result: tuple[float, dict] | None) -> None:
        nonlocal weighted_sum, weight_total
        if result is None:
            components[name] = {"score": None, "weight": 0.0, "evaluated": False,
                                "detail": {"note": "Not stated in the posting"}}
            return
        value, detail = result
        weight = WEIGHTS[name]
        weighted_sum += value * weight
        weight_total += weight
        components[name] = {
            "score": round(value * 100),
            "weight": round(weight, 3),
            "evaluated": True,
            "detail": detail,
        }

    skills_result = _score_skills(profile.skills or [], jd_skills, description)
    add("skills", skills_result)
    add("experience", _score_experience(profile.total_experience_years or 0.0, req_min, req_max))
    add("role", _score_role(title, description, profile.target_roles or [],
                            [e.get("title", "") for e in (profile.experience or [])]))
    add("education", _score_education(profile.education or [], parse_education_requirement(description)))
    add("location", _score_location(job.location or "", bool(job.is_remote), description,
                                    profile.preferred_locations or [], bool(profile.open_to_remote),
                                    profile.location or ""))
    add("salary", _score_salary(job_min, job_max, profile.expected_salary_min, profile.expected_salary_max))

    score = round((weighted_sum / weight_total) * 100, 1) if weight_total > 0 else 0.0

    # Guard against the renormalisation trap: if most of the rubric could not be
    # evaluated, the remaining components cannot justify a confident verdict, so
    # the score is pulled toward the middle rather than left at a flattering high.
    MIN_CONFIDENT_WEIGHT = 0.55
    low_confidence = weight_total < MIN_CONFIDENT_WEIGHT
    if low_confidence and weight_total > 0:
        trust = weight_total / MIN_CONFIDENT_WEIGHT
        score = round(score * trust + 50.0 * (1 - trust), 1)

    matched = skills_result[1]["matched"] if skills_result else []
    adjacent = skills_result[1]["adjacent"] if skills_result else []
    missing = skills_result[1]["missing"] if skills_result else []

    return {
        "score": score,
        "category": category_for(score),
        "components": components,
        "matched_skills": matched,
        "adjacent_skills": adjacent,
        "missing_skills": missing,
        "jd_skills": jd_skills,
        "experience_required": exp_text or (f"{req_min:g}+ years" if req_min is not None else ""),
        "evaluated_weight": round(weight_total, 3),
        "low_confidence": low_confidence,
    }


def build_rationale(result: dict, job, profile) -> str:
    bits: list[str] = []
    comp = result["components"]
    matched = result["matched_skills"]
    missing = result["missing_skills"]

    if matched:
        bits.append(
            f"You match {len(matched)} of {len(result['jd_skills'])} technologies named in the description"
            f" ({', '.join(matched[:6])}{'…' if len(matched) > 6 else ''})."
        )
    elif result["jd_skills"]:
        bits.append("None of the technologies named in this description appear on your resume.")

    exp = comp.get("experience", {})
    if exp.get("evaluated"):
        bits.append(exp["detail"].get("note", ""))
    role = comp.get("role", {})
    if role.get("evaluated"):
        bits.append(role["detail"].get("note", ""))
    loc = comp.get("location", {})
    if loc.get("evaluated"):
        bits.append(loc["detail"].get("note", ""))
    sal = comp.get("salary", {})
    if sal.get("evaluated"):
        bits.append(sal["detail"].get("note", ""))

    if missing:
        bits.append(f"Gaps to expect in an interview: {', '.join(missing[:5])}.")

    sentences = []
    for b in bits:
        b = (b or "").strip()
        if not b:
            continue
        sentences.append(b if b.endswith((".", "!", "?")) else b + ".")
    return " ".join(sentences).strip()


AI_SYSTEM = """You assess how well a candidate fits a specific job. You read the
ENTIRE job description, not just the title. You are calibrated and honest: a
score above 90 means the candidate could be shortlisted immediately; below 60
means they would likely be filtered out. Never invent facts about the candidate.
Reply with one JSON object only."""

AI_TEMPLATE = """CANDIDATE
Target roles: {roles}
Total experience: {years} years
Skills: {skills}
Education: {education}
Current location: {location} | Preferred: {preferred} | Open to remote: {remote}
Summary: {summary}

JOB
Title: {title}
Company: {company}
Location: {job_location}
Stated salary: {salary}
Description:
{description}

Return JSON:
{{
  "score": 0-100,
  "verdict": "one sentence a recruiter would agree with",
  "strengths": ["up to 4 concrete reasons this candidate fits"],
  "gaps": ["up to 4 concrete things the candidate lacks for THIS job"],
  "matched_skills": ["skills the candidate has that this job asks for"],
  "missing_skills": ["skills this job asks for that the candidate lacks"],
  "is_title_mismatch": true/false
}}"""


def score_with_ai(job, profile, db: Session | None = None) -> dict | None:
    if not ai.is_enabled(db):
        return None
    payload = AI_TEMPLATE.format(
        roles=", ".join(profile.target_roles or []) or "not specified",
        years=profile.total_experience_years or 0,
        skills=", ".join((profile.skills or [])[:60]) or "not specified",
        education="; ".join(
            f"{e.get('degree','')} {e.get('field','')} {e.get('institution','')}".strip()
            for e in (profile.education or [])
        ) or "not specified",
        location=profile.location or "not specified",
        preferred=", ".join(profile.preferred_locations or []) or "not specified",
        remote="yes" if profile.open_to_remote else "no",
        summary=(profile.summary or "")[:900],
        title=job.title or "",
        company=job.company or "",
        job_location=job.location or "not specified",
        salary=job.salary_text or "not specified",
        description=(job.description or "")[:9000],
    )
    result = ai.chat_json(AI_SYSTEM, payload, db=db, max_tokens=1200)
    if not isinstance(result, dict) or "score" not in result:
        return None
    try:
        result["score"] = max(0.0, min(100.0, float(result["score"])))
    except (TypeError, ValueError):
        return None
    return result


def score_job(job, profile, db: Session | None = None, use_ai: bool = True) -> dict:
    """Full scoring pipeline. Mutates nothing - returns a dict for the caller."""
    det = score_job_deterministic(job, profile)
    final = det["score"]
    rationale = build_rationale(det, job, profile)
    breakdown = {
        "components": det["components"],
        "deterministic_score": det["score"],
        "evaluated_weight": det["evaluated_weight"],
        "jd_skills": det["jd_skills"],
        "adjacent_skills": det["adjacent_skills"],
        "experience_required": det["experience_required"],
        "method": "deterministic",
    }
    matched = det["matched_skills"]
    missing = det["missing_skills"]

    if use_ai:
        ai_result = score_with_ai(job, profile, db=db)
        if ai_result:
            final = round(det["score"] * 0.5 + ai_result["score"] * 0.5, 1)
            breakdown["ai_score"] = ai_result["score"]
            breakdown["strengths"] = ai_result.get("strengths", [])[:4]
            breakdown["gaps"] = ai_result.get("gaps", [])[:4]
            breakdown["method"] = "deterministic+ai"
            verdict = (ai_result.get("verdict") or "").strip()
            if verdict:
                rationale = f"{verdict} {rationale}".strip()
            ai_matched = [s for s in (ai_result.get("matched_skills") or []) if isinstance(s, str)]
            ai_missing = [s for s in (ai_result.get("missing_skills") or []) if isinstance(s, str)]
            if ai_matched:
                matched = list(dict.fromkeys(matched + ai_matched))[:25]
            if ai_missing:
                missing = list(dict.fromkeys(missing + ai_missing))[:25]

    return {
        "score": final,
        "category": category_for(final),
        "breakdown": breakdown,
        "rationale": rationale[:2000],
        "matched_skills": matched,
        "missing_skills": missing,
        "scored_at": datetime.now(timezone.utc),
    }


def apply_score(job, profile, db: Session | None = None, use_ai: bool = True) -> dict:
    result = score_job(job, profile, db=db, use_ai=use_ai)
    job.match_score = result["score"]
    job.match_category = result["category"]
    job.match_breakdown = result["breakdown"]
    job.match_rationale = result["rationale"]
    job.matched_skills = result["matched_skills"]
    job.missing_skills = result["missing_skills"]
    job.scored_at = result["scored_at"]
    if not job.skills:
        job.skills = result["breakdown"].get("jd_skills", [])
    return result
