"""India location filtering for discovered jobs.

The free job sources this app ships with (Remotive, Arbeitnow, Jobicy) are
remote-first boards with worldwide coverage and no country parameter, so
without a filter an India-focused search fills up with US and EU postings.

`classify` decides whether a posting is reachable from India, and returns the
reason, which the discovery report surfaces so a drop is never silent.

Policies:
  india_or_open_remote  (default) - in India, or remote and not restricted to
                                    another country
  india_only                      - a location in India, nothing else
  india_or_any_remote             - in India, or any remote role at all
"""
from __future__ import annotations

import re

POLICIES = ("india_or_open_remote", "india_only", "india_or_any_remote")
DEFAULT_POLICY = "india_or_open_remote"

# Union territories and states, including the common older spellings that
# job boards still use.
INDIA_REGIONS = {
    "andhra pradesh", "arunachal pradesh", "assam", "bihar", "chhattisgarh",
    "chattisgarh", "goa", "gujarat", "haryana", "himachal pradesh", "jharkhand",
    "karnataka", "kerala", "madhya pradesh", "maharashtra", "manipur",
    "meghalaya", "mizoram", "nagaland", "odisha", "orissa", "punjab",
    "rajasthan", "sikkim", "tamil nadu", "tamilnadu", "telangana", "tripura",
    "uttar pradesh", "uttarakhand", "uttaranchal", "west bengal",
    "andaman and nicobar", "chandigarh", "dadra and nagar haveli", "daman and diu",
    "delhi", "new delhi", "jammu and kashmir", "jammu & kashmir", "ladakh",
    "lakshadweep", "puducherry", "pondicherry",
    "ncr", "national capital region", "delhi ncr", "delhi-ncr",
}

# Cities that matter for tech hiring, with the spellings boards actually use.
INDIA_CITIES = {
    "bangalore", "bengaluru", "mumbai", "bombay", "delhi", "new delhi", "noida",
    "gurgaon", "gurugram", "ghaziabad", "faridabad", "greater noida",
    "hyderabad", "secunderabad", "chennai", "madras", "pune", "kolkata",
    "calcutta", "ahmedabad", "gandhinagar", "surat", "vadodara", "baroda",
    "rajkot", "jaipur", "udaipur", "jodhpur", "lucknow", "kanpur", "varanasi",
    "prayagraj", "allahabad", "agra", "meerut", "indore", "bhopal", "gwalior",
    "jabalpur", "nagpur", "nashik", "nasik", "aurangabad", "thane", "navi mumbai",
    "kalyan", "pimpri", "chinchwad", "solapur", "kochi", "cochin",
    "thiruvananthapuram", "trivandrum", "kozhikode", "calicut", "thrissur",
    "coimbatore", "madurai", "tiruchirappalli", "trichy", "salem", "tirupur",
    "vellore", "mysore", "mysuru", "mangalore", "mangaluru", "hubli", "belgaum",
    "visakhapatnam", "vizag", "vijayawada", "guntur", "tirupati", "nellore",
    "warangal", "bhubaneswar", "cuttack", "patna", "ranchi", "jamshedpur",
    "dhanbad", "raipur", "bhilai", "guwahati", "shillong", "imphal", "agartala",
    "siliguri", "durgapur", "asansol", "howrah", "amritsar", "ludhiana",
    "jalandhar", "chandigarh", "mohali", "panchkula", "dehradun", "haridwar",
    "shimla", "srinagar", "jammu", "goa", "panaji", "vasco", "margao",
    "ajmer", "kota", "bikaner", "bareilly", "aligarh", "moradabad", "gorakhpur",
    "jhansi", "ujjain", "sagar", "satna", "bilaspur", "korba", "rourkela",
    "puducherry", "pondicherry", "kollam", "kannur", "alappuzha", "palakkad",
}

INDIA_WORDS = {"india", "indian", "bharat", "hindustan"}

# Remote postings open to, or at least not closed to, someone in India.
OPEN_REMOTE = {
    "worldwide", "world wide", "anywhere", "any where", "global", "globally",
    "international", "remote - worldwide", "asia", "asia pacific", "apac",
    "south asia", "asia-pacific", "any location", "location independent",
    "fully remote", "remote (global)", "remote global", "work from anywhere",
}

# Countries and regions that, when named without India, mean the role is
# somewhere else. "EMEA" is here deliberately: it is Europe, Middle East and
# Africa, which excludes India.
NON_INDIA_PLACES = {
    "united states", "usa", "u.s.a", "u.s.", "america", "american",
    "united kingdom", "england", "scotland", "wales", "britain", "british",
    "canada", "canadian", "australia", "australian", "new zealand",
    "germany", "france", "spain", "portugal", "italy", "netherlands", "holland",
    "belgium", "poland", "romania", "ukraine", "ireland", "sweden", "norway",
    "denmark", "finland", "switzerland", "austria", "czech", "hungary",
    "greece", "turkey", "israel", "singapore", "malaysia", "indonesia",
    "thailand", "vietnam", "philippines", "japan", "china", "hong kong",
    "south korea", "taiwan", "brazil", "mexico", "argentina", "colombia",
    "chile", "south africa", "nigeria", "kenya", "egypt", "dubai",
    "united arab emirates", "uae", "saudi", "qatar", "kuwait", "bahrain", "oman",
    "pakistan", "bangladesh", "sri lanka", "nepal",
    "emea", "latam", "europe", "european", "north america", "americas",
    "eu only", "us only", "uk only",
}

# Phrases in a description that close a remote role to India.
RESTRICTION_RE = re.compile(
    r"(?:"
    r"(?:must|should)\s+(?:be\s+)?(?:located|based|residing|reside|live)\s+in\s+"
    r"(?:the\s+)?(united states|usa|us|uk|united kingdom|canada|australia|eu|europe)"
    r"|authoriz(?:ed|ation)\s+to\s+work\s+in\s+the\s+(?:united states|us|uk)"
    r"|(?:us|u\.s\.|usa|uk|eu|canada|canadian|australia)[\s-]*(?:based|only|residents?)\b"
    r"|work\s+authorization\s+in\s+the\s+(?:united states|us)"
    r"|eligible\s+to\s+work\s+in\s+the\s+(?:united states|us|uk|eu)"
    r"|this\s+role\s+is\s+open\s+(?:only\s+)?to\s+candidates?\s+in\s+the\s+(?:us|uk|eu)"
    r"|no\s+(?:visa\s+)?sponsorship"
    r")",
    re.I,
)

# Major cities outside India. A remote posting tied to one of these is
# advertising that city's timezone and work authorisation, not India's.
NON_INDIA_CITIES = {
    "new york", "nyc", "brooklyn", "san francisco", "bay area", "los angeles",
    "san diego", "san jose", "seattle", "portland", "austin", "dallas",
    "houston", "chicago", "boston", "atlanta", "denver", "phoenix", "miami",
    "philadelphia", "washington dc", "washington d c", "detroit", "minneapolis",
    "charlotte", "nashville", "raleigh", "pittsburgh", "salt lake city",
    "las vegas", "orlando", "tampa", "columbus", "kansas city", "st louis",
    "london", "manchester", "birmingham uk", "edinburgh", "glasgow", "bristol",
    "dublin", "paris", "berlin", "munich", "hamburg", "frankfurt", "cologne",
    "amsterdam", "rotterdam", "brussels", "madrid", "barcelona", "lisbon",
    "milan", "rome", "zurich", "geneva", "vienna", "prague", "warsaw",
    "krakow", "bucharest", "budapest", "stockholm", "oslo", "copenhagen",
    "helsinki", "athens", "istanbul", "tel aviv",
    "toronto", "vancouver", "montreal", "calgary", "ottawa",
    "sydney", "melbourne", "brisbane", "perth", "auckland", "wellington",
    "tokyo", "osaka", "seoul", "beijing", "shanghai", "shenzhen", "taipei",
    "hong kong", "singapore", "kuala lumpur", "jakarta", "bangkok", "manila",
    "ho chi minh", "hanoi", "sao paulo", "rio de janeiro", "buenos aires",
    "mexico city", "bogota", "santiago", "lima", "cape town", "johannesburg",
    "nairobi", "lagos", "cairo", "abu dhabi", "doha", "riyadh",
}

# A trailing US/Canada state or province code, e.g. "Austin, TX" or "Remote, CA".
US_STATE_RE = re.compile(
    r",\s*(?:AL|AK|AZ|AR|CA|CO|CT|DE|FL|GA|HI|ID|IL|IN|IA|KS|KY|LA|ME|MD|MA|MI"
    r"|MN|MS|MO|MT|NE|NV|NH|NJ|NM|NY|NC|ND|OH|OK|OR|PA|RI|SC|SD|TN|TX|UT|VT|VA"
    r"|WA|WV|WI|WY|DC|ON|BC|QC|AB|MB|SK|NS|NB)\b",
)

# Standalone country abbreviations, checked only against the location field
# (too ambiguous to look for inside a description).
ABBREV_RE = re.compile(r"\b(?:u\.?s\.?a?|u\.?k|e\.?u)\b", re.I)

_WORD_SPLIT = re.compile(r"[^a-z&]+")


def _tokens(text: str) -> set[str]:
    return {t for t in _WORD_SPLIT.split(text.lower()) if t}


def _contains_phrase(text: str, phrases: set[str]) -> str:
    """Return the first phrase found as a whole word/phrase, else ''."""
    low = f" {re.sub(r'[^a-z0-9& ]+', ' ', text.lower())} "
    low = re.sub(r"\s+", " ", low)
    for phrase in phrases:
        if f" {phrase} " in low:
            return phrase
    return ""


def looks_indian(location: str) -> str:
    """The India signal found in a location string, or ''."""
    if not location:
        return ""
    hit = _contains_phrase(location, INDIA_WORDS)
    if hit:
        return hit
    hit = _contains_phrase(location, INDIA_CITIES)
    if hit:
        return hit
    return _contains_phrase(location, INDIA_REGIONS)


def mentions_other_country(location: str) -> str:
    """The non-India place named in a location string, or ''."""
    hit = _contains_phrase(location, NON_INDIA_PLACES)
    if hit:
        return hit
    hit = _contains_phrase(location, NON_INDIA_CITIES)
    if hit:
        return hit
    m = US_STATE_RE.search(location or "")
    if m:
        return m.group(0).lstrip(", ").strip()
    m = ABBREV_RE.search(location or "")
    if m:
        return m.group(0)
    return ""


def open_remote_signal(location: str) -> str:
    return _contains_phrase(location, OPEN_REMOTE)


def is_remote(location: str, flagged_remote: bool = False) -> bool:
    if flagged_remote:
        return True
    return bool(re.search(r"\bremote\b|\bwork from home\b|\bwfh\b|\bdistributed\b",
                          location or "", re.I))


def classify(
    location: str,
    description: str = "",
    flagged_remote: bool = False,
    policy: str = DEFAULT_POLICY,
) -> tuple[bool, str]:
    """Decide whether a posting is reachable from India.

    Returns (keep, reason). The reason is shown in the discovery report so a
    dropped job is always explainable.
    """
    if policy not in POLICIES:
        policy = DEFAULT_POLICY

    location = (location or "").strip()
    india_hit = looks_indian(location)
    if india_hit:
        return True, f"location names {india_hit}"

    # An India mention in the body still counts when the location field is bare.
    if not location or location.lower() in {"remote", "anywhere", "n/a", "not stated"}:
        body_hit = looks_indian((description or "")[:1500])
        if body_hit:
            return True, f"description names {body_hit}"

    remote = is_remote(location, flagged_remote)

    if policy == "india_only":
        return False, f"not in India ({location or 'no location given'})"

    if not remote:
        where = location or "no location given"
        return False, f"on-site outside India ({where})"

    if policy == "india_or_any_remote":
        return True, "remote role"

    # india_or_open_remote
    open_hit = open_remote_signal(location)
    if open_hit:
        return True, f"remote, open to {open_hit}"

    other = mentions_other_country(location)
    if other:
        return False, f"remote but restricted to {other}"

    restriction = RESTRICTION_RE.search(description or "")
    if restriction:
        snippet = restriction.group(0).strip()[:60]
        return False, f"remote but restricted ({snippet})"

    return True, "remote, no country restriction stated"
