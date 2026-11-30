"""De-duplication, relevance scoring and ranking against a Profile."""

import re

from .config import RECENT_DAYS
from .eligibility import is_eligible_for_india
from .util import utcnow


def job_key(job):
    """Identity used for de-duplication: normalized (title, company)."""
    return (re.sub(r"\s+", " ", job["title"].lower()).strip(),
            re.sub(r"\s+", " ", job["company"].lower()).strip())


def dedupe(jobs):
    """Drop untitled jobs and repeats of the same title at the same company,
    keeping the first occurrence (source order decides which one wins)."""
    seen, out = set(), []
    for j in jobs:
        k = job_key(j)
        if k in seen or not j["title"]:
            continue
        seen.add(k)
        out.append(j)
    return out


def _count(terms, text):
    return sum(1 for t in terms if t in text)


def score(job, profile, now=None):
    """Score one job for a profile.

    Returns a scored *copy* of the job (with "score" and "matched_skills"), or
    None if it fails a hard gate: no role term, a missing required term, or
    not workable from India. The input dict is never modified, so the same
    raw job can be scored by several profiles independently.
    """
    title = job["title"].lower()
    tags = " ".join(job["tags"]).lower()
    desc = job["description"].lower()
    blob = f"{title} {tags} {desc}"

    if not any(t in blob for t in profile.role_core):
        return None
    if any(t not in blob for t in profile.required_terms):
        return None
    if not is_eligible_for_india(job):
        return None

    s = 0.0
    s += 10 * _count(profile.role_core, title)
    s += 5 * _count(profile.role_core, tags)
    s += 2 * min(_count(profile.role_core, desc), 2)

    s += 3 * _count(profile.skills_high, blob)
    s += 1.5 * _count(profile.skills_med, blob)
    s += 1 * _count(profile.nice_to_have, blob)
    s -= 8 * _count(profile.negative, blob)

    # recency bonus
    if job["posted"]:
        age = ((now or utcnow()) - job["posted"]).days
        if age <= 1:
            s += 4
        elif age <= 3:
            s += 2

    scored = dict(job)
    scored["score"] = round(s, 1)
    scored["matched_skills"] = sorted({
        t for t in (profile.skills_high + profile.skills_med + profile.nice_to_have)
        if t in blob
    })
    return scored


def recent_enough(job, now=None, days=RECENT_DAYS):
    if not job["posted"]:
        return True  # keep undated jobs; many RSS items lack reliable dates
    return ((now or utcnow()) - job["posted"]).days <= days


def rank(jobs, profile, now=None):
    """Score every job, keep positive and recent ones, best first."""
    scored = [score(j, profile, now) for j in jobs]
    scored = [j for j in scored if j and j["score"] > 0 and recent_enough(j, now)]
    scored.sort(key=lambda j: j["score"], reverse=True)
    return scored
