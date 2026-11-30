"""Small helpers used across sources, scoring and state."""

import datetime as dt
import re


def utcnow():
    """Current UTC time as a naive datetime (all job dates are stored naive UTC)."""
    return dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)


def parse_date(value):
    """Parse the date formats the job sources use; return naive UTC or None."""
    if not value:
        return None
    if isinstance(value, (int, float)):
        try:
            return dt.datetime.fromtimestamp(int(value), dt.timezone.utc).replace(tzinfo=None)
        except Exception:
            return None
    s = str(value)
    for fmt in ("%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%S",
                "%Y-%m-%d %H:%M:%S", "%Y-%m-%d", "%a, %d %b %Y %H:%M:%S %z"):
        try:
            d = dt.datetime.strptime(s.split(".")[0].replace("Z", "+0000"), fmt)
            return d.replace(tzinfo=None)
        except Exception:
            continue
    return None


def strip_html(text):
    """Replace HTML tags with spaces (good enough for keyword matching)."""
    return re.sub("<[^>]+>", " ", text or "")
