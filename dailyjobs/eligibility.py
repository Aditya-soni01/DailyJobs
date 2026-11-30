"""India-eligibility filter: decides whether a remote job can plausibly be
worked from India. Used by both profiles and by the ATS layer."""

import re

# India-eligibility: always-on for BOTH pipelines and the ATS layer.
# A job is dropped unless Indians can plausibly apply to it.

# Reliable positive signal from the *structured location field itself*
# (e.g. "Worldwide", "APAC", "India, APAC, Europe"). Trusted even if the
# description also contains contradictory boilerplate — deliberately set
# location fields are the least ambiguous data we get from any source.
_LOCATION_ALLOW = re.compile(
    r"\b(india|apac|asia|worldwide|anywhere|global|international|"
    r"all countries)\b", re.I)

# Free-text signal is far noisier — companies routinely describe themselves
# as a "global brand" or mention "APAC/EMEA subsidiaries" as boilerplate
# with zero bearing on where THIS role can actually be worked. Bare region
# words are therefore never trusted here (only the structured location
# field is reliable enough for that) — only explicit "you may work from
# anywhere/India" phrasing about the role itself counts.
_DESC_ALLOW = re.compile(
    r"\b("
    r"work(ing)? from anywhere|remote from anywhere|apply from anywhere|"
    r"open to (candidates|applicants)[\w\s,]{0,30}"
    r"(anywhere|worldwide|globally|any country|india)|"
    r"hir(?:e|ing)[\w\s,]{0,20}(anywhere|worldwide|globally|in india|from india)|"
    r"no (?:location|geographic) restrictions?|"
    r"candidates? (?:from|in|based) any(?:where)? (?:country|location)|"
    r"remote[- ]?(?:role|position|job)?[\s,-]*(?:worldwide|anywhere)|"
    r"(?:this role|this position|the role) is (?:fully )?open (?:to|worldwide|globally)"
    r")\b", re.I)

# Phrases that restrict a role to a region/work-authorization that excludes India.
# NOTE: text is run through _normalize_abbrev() before matching, so "u.s."/
# "u.k." have already become "us"/"uk" — no need for period-literal alternatives.
_ELIGIBLE_EXCLUDE = re.compile(
    r"\b("
    r"us only|us-only|us-based|us citizen|us resident|us permanent resident|"
    r"authorized to work in (the )?us\b|authorized to work in the united states|"
    r"must be (located|based|residing) in the (us|united states)|"
    r"must reside in the (us|united states)|"
    r"must live in the (us|united states)|"
    r"work authorization required|unrestricted work authorization|"
    r"no (visa )?sponsorship|sponsorship (is )?not (available|provided)|"
    r"green card holders?( only)?|must have a green card|"
    r"right to work in the (us|uk|united kingdom)|"
    r"eu only|europe only|uk only|uk resident|uk citizen|"
    r"canada only|australia only|new zealand only|"
    r"must be (in|based in) (the )?(uk|europe|canada|australia)|"
    r"(est|pst|cst|mst|cet) time ?zone required|"
    r"must overlap with (us|est|pst|cst|mst) (business )?hours|"
    r"us business hours overlap"
    r")\b", re.I)

# Single-country/state/city location strings that, absent any positive signal
# above, mean the role is not actually open to India.
_NON_INDIA_LOCATIONS = {
    "united states", "usa", "us", "united kingdom", "uk", "canada",
    "australia", "new zealand", "germany", "france", "ireland",
    "netherlands", "spain", "italy", "poland", "singapore",
    "alabama", "alaska", "arizona", "arkansas", "california", "colorado",
    "connecticut", "delaware", "florida", "georgia", "hawaii", "idaho",
    "illinois", "indiana", "iowa", "kansas", "kentucky", "louisiana",
    "maine", "maryland", "massachusetts", "michigan", "minnesota",
    "mississippi", "missouri", "montana", "nebraska", "nevada",
    "new hampshire", "new jersey", "new mexico", "new york",
    "north carolina", "north dakota", "ohio", "oklahoma", "oregon",
    "pennsylvania", "rhode island", "south carolina", "south dakota",
    "tennessee", "texas", "utah", "vermont", "virginia", "washington",
    "west virginia", "wisconsin", "wyoming",
    "san francisco", "new york city", "los angeles", "seattle", "boston",
    "chicago", "austin", "denver", "atlanta", "dallas", "houston", "miami",
    "washington dc", "philadelphia", "san diego", "portland", "phoenix",
    "london", "toronto", "vancouver", "berlin", "dublin", "amsterdam",
    "paris", "madrid", "warsaw", "sydney", "melbourne",
}

_LOCATION_FILLER_WORDS = {
    "remote", "fully", "100", "distributed", "anywhere", "home", "work",
    "from", "wfh", "based", "only", "office", "hybrid", "flexible",
    "location", "in", "the", "or", "and", "region",
}
# Unambiguous US state postal codes (excludes ones that collide with common
# English words, e.g. "or", "in", "me", "hi", "ok", "la").
_SAFE_US_STATE_ABBR = {
    "ca", "ny", "tx", "wa", "ma", "co", "ga", "fl", "pa", "oh", "mi",
    "nc", "va", "nj", "az", "mn", "wi", "md", "ct", "nv", "tn", "il",
}


def _normalize_abbrev(text):
    """Collapse dotted abbreviations ("U.S.", "U.S.A.", "U.K.") to plain
    letters so downstream regexes don't need period-literal alternatives —
    a trailing \\b right after a "." never matches (both are non-word chars),
    which silently broke matching on strings like "Remote in U.S." otherwise."""
    return (text.replace("u.s.a.", "usa")
                .replace("u.s.", "us")
                .replace("u.k.", "uk"))


def _clean_location_segment(segment):
    tokens = [t for t in re.sub(r"[^a-z ]", " ", segment).split() if t]
    return tokens


def _location_is_locked_out(location):
    """True if the structured location field names one or more non-India
    places (country/state/major city) — e.g. "Ohio, United States" or
    "San Francisco, CA" — with no sign of remote flexibility. A location
    with any unrecognized segment is left ambiguous (not locked out)."""
    segments = re.split(r"[,/]| - | or ", location)
    matched_any = False
    for seg in segments:
        tokens = _clean_location_segment(seg)
        if not tokens:
            continue
        if any(t in _SAFE_US_STATE_ABBR for t in tokens):
            matched_any = True
            continue
        tokens = [t for t in tokens if t not in _LOCATION_FILLER_WORDS]
        if not tokens:
            continue
        if " ".join(tokens) in _NON_INDIA_LOCATIONS:
            matched_any = True
        else:
            return False
    return matched_any


# Catches restrictions that only show up in the job title, e.g. a Greenhouse
# posting whose structured location is a broad region code ("Remote in AMER")
# but whose title says "(Remote in Louisiana)" / "(Remote in United States)".
_NON_INDIA_PLACE_ALT = "|".join(
    re.escape(p) for p in sorted(_NON_INDIA_LOCATIONS, key=len, reverse=True))
_REMOTE_IN_PLACE = re.compile(
    rf"\bremote (?:in|from|for) (?:the )?({_NON_INDIA_PLACE_ALT})\b", re.I)


def is_eligible_for_india(job):
    """Return True if the job can plausibly be worked from India.
    Always-on for the QA/SDET pipeline, the Python pipeline, and ATS fetches."""
    location = _normalize_abbrev((job.get("location", "") or "").lower())
    title = _normalize_abbrev((job.get("title", "") or "").lower())
    description = _normalize_abbrev((job.get("description", "") or "").lower())
    # Title carries real location info for some ATS boards (e.g. Greenhouse
    # postings whose structured location is just a broad region code).
    description = f"{title} {description}"

    # Structured location field says India/APAC/worldwide/etc. — trust it.
    if _LOCATION_ALLOW.search(location):
        return True

    blob = f"{location} {description}"
    if _ELIGIBLE_EXCLUDE.search(blob) or _REMOTE_IN_PLACE.search(blob):
        return False

    # Explicit "open to anyone/India" phrasing in the free text — but not
    # bare marketing words like "global company" or "worldwide brand".
    if _DESC_ALLOW.search(description):
        return True

    if _location_is_locked_out(location):
        return False
    return True
