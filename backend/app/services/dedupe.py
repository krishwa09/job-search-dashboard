"""Duplicate job detection.

The same vacancy routinely appears on four portals at once with slightly
different titles. A job is considered a duplicate when it is the same company,
the same city and a near-identical title.
"""
from __future__ import annotations

import hashlib
import re
from difflib import SequenceMatcher

LEGAL_SUFFIXES = re.compile(
    r"\b(pvt\.?|private|ltd\.?|limited|llp|llc|inc\.?|corp\.?|corporation|co\.?|"
    r"gmbh|plc|technologies|technology|solutions|services|software|systems|labs|"
    r"india|global|group|holdings|consulting|consultancy)\b",
    re.I,
)

TITLE_NOISE = re.compile(
    r"\(.*?\)|\[.*?\]|\b(urgent|urgently|immediate joiner[s]?|hiring|we are hiring|"
    r"apply now|work from home|wfh|remote|hybrid|onsite|on-site|full[- ]time|part[- ]time|"
    r"contract|permanent|freelance|walk[- ]?in|job id\s*[:#]?\s*\w+|ref\s*[:#]?\s*\w+|"
    r"req\s*[:#]?\s*\w+|\d+\s*[-–]\s*\d+\s*(?:yrs?|years?)|\d+\+?\s*(?:yrs?|years?))\b",
    re.I,
)

CITY_ALIASES = {
    "gurgaon": "gurugram",
    "bangalore": "bengaluru",
    "bombay": "mumbai",
    "calcutta": "kolkata",
    "madras": "chennai",
    "new delhi": "delhi",
    "trivandrum": "thiruvananthapuram",
    "pondicherry": "puducherry",
    "mysore": "mysuru",
    "baroda": "vadodara",
    "ncr": "delhi",
    "delhi ncr": "delhi",
}

SENIORITY = re.compile(r"\b(sr|snr|senior|jr|junior|lead|principal|staff|associate|trainee|intern|i{1,3}|iv|v|\d)\b", re.I)


def normalize_company(value: str) -> str:
    if not value:
        return ""
    text = value.lower()
    text = re.sub(r"[^a-z0-9& ]+", " ", text)
    text = LEGAL_SUFFIXES.sub(" ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def normalize_title(value: str, keep_seniority: bool = True) -> str:
    if not value:
        return ""
    text = TITLE_NOISE.sub(" ", value.lower())
    text = re.sub(r"[^a-z0-9+#/ ]+", " ", text)
    if not keep_seniority:
        text = SENIORITY.sub(" ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def normalize_city(value: str) -> str:
    if not value:
        return ""
    first = re.split(r"[,/|]", value)[0].strip().lower()
    first = re.sub(r"[^a-z ]+", "", first).strip()
    if "remote" in value.lower() or "anywhere" in value.lower():
        return "remote"
    return CITY_ALIASES.get(first, first)


def fingerprint(company: str, title: str, location: str) -> str:
    key = "|".join([
        normalize_company(company),
        normalize_title(title, keep_seniority=True),
        normalize_city(location),
    ])
    return hashlib.sha1(key.encode("utf-8")).hexdigest()


def title_similarity(a: str, b: str) -> float:
    na, nb = normalize_title(a), normalize_title(b)
    if not na or not nb:
        return 0.0
    if na == nb:
        return 1.0
    seq = SequenceMatcher(None, na, nb).ratio()
    ta, tb = set(na.split()), set(nb.split())
    jaccard = len(ta & tb) / len(ta | tb) if (ta | tb) else 0.0
    return max(seq, jaccard)


def seniority_tokens(title: str) -> set[str]:
    canon = {"sr": "senior", "snr": "senior", "jr": "junior"}
    found = set()
    for m in SENIORITY.finditer(normalize_title(title)):
        token = m.group(0).lower()
        found.add(canon.get(token, token))
    return found


def is_duplicate(a_company: str, a_title: str, a_location: str,
                 b_company: str, b_title: str, b_location: str,
                 threshold: float = 0.75) -> bool:
    """Fuzzy second pass for jobs whose exact fingerprints differ.

    Requires the same employer and city, and refuses to merge two postings whose
    stated seniority differs - "Senior SDET" and "Junior SDET" at one company are
    two real vacancies, not one listing written twice.
    """
    ca, cb = normalize_company(a_company), normalize_company(b_company)
    if not ca or not cb:
        return False
    if ca != cb and title_similarity(ca, cb) < 0.9:
        return False
    la, lb = normalize_city(a_location), normalize_city(b_location)
    if la and lb and la != lb and "remote" not in (la, lb):
        return False
    sa, sb = seniority_tokens(a_title), seniority_tokens(b_title)
    if sa and sb and not (sa & sb):
        return False
    return title_similarity(a_title, b_title) >= threshold
