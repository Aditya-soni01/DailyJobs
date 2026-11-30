"""Seen-job history: one JSON file per profile mapping job URL -> first-sent
timestamp, so the same job is never emailed twice. The workflow commits these
files back to the repo after every run."""

import datetime as dt
import json

from .config import SEEN_TTL_DAYS
from .util import utcnow


def load_seen(path):
    """Return the stored history, or {} if the file is missing or unreadable."""
    try:
        with open(path) as f:
            return json.load(f)
    except Exception:
        return {}


def save_seen(seen, path, now=None, ttl_days=SEEN_TTL_DAYS):
    """Write the history, dropping entries older than ttl_days."""
    cutoff = ((now or utcnow()) - dt.timedelta(days=ttl_days)).isoformat()
    seen = {u: ts for u, ts in seen.items() if ts >= cutoff}
    with open(path, "w") as f:
        json.dump(seen, f, indent=0)


def filter_unseen(jobs, seen, now=None):
    """Return jobs whose URL isn't in `seen`, and record them in `seen`.

    Every fresh job is recorded, including ones later cut by the digest's
    top-N limit, so the next day's digest only shows newly posted roles.
    """
    stamp = (now or utcnow()).isoformat()
    fresh = [j for j in jobs if j["url"] and j["url"] not in seen]
    for j in fresh:
        seen[j["url"]] = stamp
    return fresh
