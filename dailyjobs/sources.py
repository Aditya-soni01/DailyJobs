"""Public job boards (JSON APIs and RSS feeds, no API keys needed).

Each fetcher returns a list of normalized job dicts:
    {title, company, url, tags (list[str]), location, posted (datetime|None),
     description, source}
The pipeline wraps every fetcher, so one dead source never kills the run.
"""

import re

import requests

try:
    import feedparser  # only needed for the RSS-based sources
except ImportError:
    feedparser = None

from .config import TIMEOUT, UA
from .util import parse_date as _parse_date

def fetch_remoteok(limit=None):
    r = requests.get("https://remoteok.com/api", headers=UA, timeout=TIMEOUT)
    r.raise_for_status()
    data = r.json()
    out = []
    for j in data:
        if not isinstance(j, dict) or "position" not in j:
            continue  # first element is legal metadata
        out.append({
            "title": j.get("position", ""),
            "company": j.get("company", ""),
            "url": j.get("url", ""),
            "tags": [t.lower() for t in j.get("tags", [])],
            "location": j.get("location", "Remote"),
            "posted": _parse_date(j.get("date")),
            "description": j.get("description", ""),
            "source": "RemoteOK",
        })
        if limit and len(out) >= limit:
            break
    return out


def fetch_remotive(limit=None):
    r = requests.get("https://remotive.com/api/remote-jobs?limit=200",
                     headers=UA, timeout=TIMEOUT)
    r.raise_for_status()
    out = []
    for j in r.json().get("jobs", []):
        out.append({
            "title": j.get("title", ""),
            "company": j.get("company_name", ""),
            "url": j.get("url", ""),
            "tags": [t.lower() for t in j.get("tags", [])],
            "location": j.get("candidate_required_location", "Remote"),
            "posted": _parse_date(j.get("publication_date")),
            "description": j.get("description", ""),
            "source": "Remotive",
        })
        if limit and len(out) >= limit:
            break
    return out


def fetch_arbeitnow(limit=None):
    r = requests.get("https://www.arbeitnow.com/api/job-board-api",
                     headers=UA, timeout=TIMEOUT)
    r.raise_for_status()
    out = []
    for j in r.json().get("data", []):
        if not j.get("remote", False):
            continue
        out.append({
            "title": j.get("title", ""),
            "company": j.get("company_name", ""),
            "url": j.get("url", ""),
            "tags": [t.lower() for t in (j.get("tags", []) + j.get("job_types", []))],
            "location": j.get("location", "Remote"),
            "posted": _parse_date(j.get("created_at")),
            "description": j.get("description", ""),
            "source": "Arbeitnow",
        })
        if limit and len(out) >= limit:
            break
    return out


def fetch_jobicy(limit=None):
    r = requests.get("https://jobicy.com/api/v2/remote-jobs?count=100",
                     headers=UA, timeout=TIMEOUT)
    r.raise_for_status()
    out = []
    for j in r.json().get("jobs", []):
        industries = j.get("jobIndustry", [])
        jtypes = j.get("jobType", [])
        tags = [str(t).lower() for t in (industries + jtypes)]
        out.append({
            "title": j.get("jobTitle", ""),
            "company": j.get("companyName", ""),
            "url": j.get("url", ""),
            "tags": tags,
            "location": j.get("jobGeo", "Remote"),
            "posted": _parse_date(j.get("pubDate")),
            "description": j.get("jobExcerpt", ""),
            "source": "Jobicy",
        })
        if limit and len(out) >= limit:
            break
    return out


def fetch_wwr(limit=None):
    if feedparser is None:
        return []
    feeds = [
        "https://weworkremotely.com/categories/remote-programming-jobs.rss",
        "https://weworkremotely.com/categories/remote-devops-sysadmin-jobs.rss",
    ]
    out = []
    for url in feeds:
        feed = feedparser.parse(url)
        for e in feed.entries:
            title = e.get("title", "")
            company = ""
            if ":" in title:                       # WWR titles look like "Company: Role"
                company, _, title = title.partition(":")
            out.append({
                "title": title.strip(),
                "company": company.strip(),
                "url": e.get("link", ""),
                "tags": [],
                "location": "Remote",
                "posted": _parse_date(e.get("published")),
                "description": re.sub("<[^>]+>", " ", e.get("summary", "")),
                "source": "WeWorkRemotely",
            })
            if limit and len(out) >= limit:
                return out
    return out


def fetch_himalayas(limit=None):
    """Pull QA/SDET roles from Himalayas free public API (no key required)."""
    queries = ["QA", "SDET", "test automation"]
    seen_urls = set()
    out = []
    for q in queries:
        try:
            url = f"https://himalayas.app/jobs/api/search?q={requests.utils.quote(q)}&seniority=Senior"
            r = requests.get(url, headers=UA, timeout=TIMEOUT)
            r.raise_for_status()
            for j in r.json().get("jobs", []):
                apply_url = j.get("applicationLink") or j.get("guid") or j.get("url", "")
                if not apply_url or apply_url in seen_urls:
                    continue
                seen_urls.add(apply_url)
                tags = []
                for field in ("categories", "keywords"):
                    val = j.get(field, [])
                    if isinstance(val, list):
                        tags.extend(str(v).lower() for v in val)
                    elif isinstance(val, str):
                        tags.append(val.lower())
                out.append({
                    "title": j.get("title", ""),
                    "company": j.get("companyName", ""),
                    "url": apply_url,
                    "tags": tags,
                    "location": ", ".join(j.get("locationRestrictions", [])) or "Remote",
                    "posted": _parse_date(j.get("pubDate") or j.get("publishedDate")),
                    "description": j.get("excerpt") or j.get("description", ""),
                    "source": "Himalayas",
                })
                if limit and len(out) >= limit:
                    return out
        except Exception as e:
            print(f"[warn] himalayas query '{q}': {e}")
    return out


def fetch_working_nomads(limit=None):
    """Pull remote jobs from Working Nomads public JSON API (no key required)."""
    out = []
    try:
        r = requests.get("https://www.workingnomads.com/api/exposed_jobs/",
                         headers=UA, timeout=TIMEOUT)
        r.raise_for_status()
        jobs = r.json()
        if not isinstance(jobs, list):
            jobs = jobs.get("jobs", [])
        for j in jobs:
            tags = []
            cats = j.get("tags", [])
            if isinstance(cats, list):
                tags = [str(c).lower() for c in cats]
            out.append({
                "title": j.get("title", ""),
                "company": j.get("company", ""),
                "url": j.get("url", "") or j.get("external_link", ""),
                "tags": tags,
                "location": j.get("location", "Remote"),
                "posted": _parse_date(j.get("pub_date") or j.get("created_at")),
                "description": j.get("description", ""),
                "source": "WorkingNomads",
            })
            if limit and len(out) >= limit:
                break
    except Exception as e:
        print(f"[warn] working_nomads JSON failed: {e}")
        # Fallback: try RSS if feedparser is available
        if feedparser is not None:
            try:
                feed = feedparser.parse("https://www.workingnomads.com/feed/")
                for e in feed.entries:
                    out.append({
                        "title": e.get("title", ""),
                        "company": "",
                        "url": e.get("link", ""),
                        "tags": [],
                        "location": "Remote",
                        "posted": _parse_date(e.get("published")),
                        "description": re.sub("<[^>]+>", " ", e.get("summary", "")),
                        "source": "WorkingNomads",
                    })
                    if limit and len(out) >= limit:
                        break
            except Exception as e2:
                print(f"[warn] working_nomads RSS also failed: {e2}")
    return out


def _fetch_simple_rss(url, source_name, limit=None):
    """Generic RSS-feed fetcher for boards whose feed items are already
    plain "Title @ Company"-style postings (NoDesk, Jobspresso, Pangian,
    Virtual Vocations, ...). Returns [] quietly if feedparser is missing
    or the feed can't be reached, so a dead/renamed feed never kills the run."""
    if feedparser is None:
        return []
    out = []
    try:
        feed = feedparser.parse(url)
        for e in feed.entries:
            out.append({
                "title": e.get("title", ""),
                "company": e.get("author", "") or "",
                "url": e.get("link", ""),
                "tags": [t.get("term", "").lower() for t in e.get("tags", [])] if e.get("tags") else [],
                "location": "Remote",
                "posted": _parse_date(e.get("published")),
                "description": re.sub("<[^>]+>", " ", e.get("summary", "")),
                "source": source_name,
            })
            if limit and len(out) >= limit:
                break
    except Exception as e:
        print(f"[warn] {source_name} RSS failed: {e}")
    return out


def fetch_nodesk(limit=None):
    return _fetch_simple_rss("https://nodesk.co/remote-jobs/index.xml", "NoDesk", limit)


def fetch_jobspresso(limit=None):
    return _fetch_simple_rss("https://jobspresso.co/feed/?post_type=job_listing", "Jobspresso", limit)


def fetch_pangian(limit=None):
    return _fetch_simple_rss("https://pangian.com/feed/?post_type=job_listing", "Pangian", limit)


def fetch_virtual_vocations(limit=None):
    return _fetch_simple_rss("https://www.virtualvocations.com/jobs/rss", "VirtualVocations", limit)
