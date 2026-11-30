"""Fetch every source once, then run each profile over the shared job pool.

Per profile: dedupe -> score/rank -> drop already-sent jobs -> top N ->
optional Gemini re-rank -> email (or print with --dry-run). The seen-history
is saved even when the email fails, so a re-run never resends the same jobs.
"""

import argparse
import datetime as dt

from . import gemini
from .ats import fetch_ats
from .digest import build_html, print_digest, resolve_recipient, send_email
from .profiles import PROFILES
from .scoring import dedupe, rank
from .sources import (fetch_arbeitnow, fetch_himalayas, fetch_jobicy,
                      fetch_jobspresso, fetch_nodesk, fetch_pangian,
                      fetch_remoteok, fetch_remotive, fetch_virtual_vocations,
                      fetch_working_nomads, fetch_wwr)
from .state import filter_unseen, load_seen, save_seen

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

SOURCES = [
    fetch_remoteok,
    fetch_remotive,
    fetch_arbeitnow,
    fetch_jobicy,
    fetch_wwr,
    fetch_himalayas,
    fetch_working_nomads,
    fetch_nodesk,
    fetch_jobspresso,
    fetch_pangian,
    fetch_virtual_vocations,
    fetch_ats,
]


def gather_jobs(limit=None, sources=SOURCES):
    """Call every source; a failing source is logged and skipped."""
    all_jobs, errors = [], []
    for fn in sources:
        name = fn.__name__.replace("fetch_", "")
        try:
            jobs = fn(limit=limit)
            all_jobs.extend(jobs)
            print(f"[ok]   {name}: {len(jobs)} jobs")
        except Exception as e:                     # noqa: BLE001 — keep going
            errors.append(f"{name}: {e}")
            print(f"[fail] {name}: {e}")
    return all_jobs, errors


def select_jobs(raw, profile, seen):
    """Rank the raw pool for a profile and keep the top N not sent before.
    Records the fresh jobs in `seen`."""
    jobs = rank(dedupe(raw), profile)
    print(f"[info] {len(jobs)} jobs passed the {profile.name} filter")
    jobs = filter_unseen(jobs, seen)[:profile.top_n]
    print(f"[info] {len(jobs)} new {profile.name} jobs after dedupe-vs-history")
    return jobs


def run_profile(profile, raw, errors, dry_run=False):
    print(f"\n[info] === {profile.name} pipeline ===")
    seen = load_seen(profile.seen_file)
    jobs = gemini.annotate(select_jobs(raw, profile, seen), profile)

    html_body = build_html(jobs, errors, profile.heading) if jobs else profile.empty_html

    if dry_run:
        if jobs:
            print_digest(jobs, errors, label=profile.name)
        else:
            print(f"[info] No new {profile.name} jobs matched today.")
        with open(profile.digest_file, "w", encoding="utf-8") as f:
            f.write(html_body)
        print(f"[dry-run] {profile.digest_file} written. No email sent.")
        return

    subject = profile.subject.format(count=len(jobs), date=dt.date.today())
    try:
        send_email(html_body, len(jobs), to=resolve_recipient(profile), subject=subject)
    except Exception as e:
        print(f"[fail] {profile.name} email: {e}")
    finally:
        # Always persist seen-state so re-runs don't resend the same jobs
        save_seen(seen, profile.seen_file)
        with open(profile.digest_file, "w", encoding="utf-8") as f:
            f.write(html_body)


def parse_args(argv=None):
    p = argparse.ArgumentParser(description="Daily remote job digest")
    p.add_argument("--dry-run", action="store_true",
                   help="Print digests and write the HTML files — no email, no secrets needed")
    p.add_argument("--limit", type=int, default=None, metavar="N",
                   help="Cap jobs fetched per source (useful for fast local runs)")
    return p.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    # Fetch once — every profile shares the same raw job pool
    raw, errors = gather_jobs(limit=args.limit)
    print(f"[info] gathered {len(raw)} raw jobs")
    for profile in PROFILES:
        run_profile(profile, raw, errors, dry_run=args.dry_run)
