import dataclasses
import datetime as dt

from dailyjobs.pipeline import gather_jobs, select_jobs
from dailyjobs.profiles import QA_SDET
from dailyjobs.state import filter_unseen, load_seen, save_seen

NOW = dt.datetime(2026, 11, 30, 12, 0)


def test_filter_unseen_records_new_urls_and_skips_known_and_blank():
    seen = {"https://a": "2026-11-29T08:00:00"}
    jobs = [{"url": "https://a"}, {"url": "https://b"}, {"url": ""}]
    fresh = filter_unseen(jobs, seen, now=NOW)
    assert [j["url"] for j in fresh] == ["https://b"]
    assert seen["https://b"] == NOW.isoformat()


def test_save_seen_prunes_entries_older_than_ttl(tmp_path):
    path = tmp_path / "seen.json"
    seen = {"old": (NOW - dt.timedelta(days=22)).isoformat(),
            "recent": (NOW - dt.timedelta(days=3)).isoformat()}
    save_seen(seen, path, now=NOW)
    assert load_seen(path) == {"recent": seen["recent"]}


def test_load_seen_tolerates_missing_or_corrupt_files(tmp_path):
    assert load_seen(tmp_path / "missing.json") == {}
    bad = tmp_path / "bad.json"
    bad.write_text("{not json")
    assert load_seen(bad) == {}


def test_gather_jobs_survives_a_failing_source():
    def fetch_good(limit=None):
        return [{"title": "QA Engineer"}]

    def fetch_broken(limit=None):
        raise TimeoutError("board is down")

    jobs, errors = gather_jobs(sources=[fetch_broken, fetch_good])
    assert jobs == [{"title": "QA Engineer"}]
    assert errors == ["broken: board is down"]


def test_select_jobs_applies_top_n_but_records_every_fresh_job():
    now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
    raw = [{"title": f"QA Engineer {i}", "company": "Acme", "url": f"https://q/{i}",
            "tags": [], "location": "Worldwide", "posted": now,
            "description": "Selenium" * (i + 1), "source": "test"} for i in range(3)]
    seen = {}
    picked = select_jobs(raw, dataclasses.replace(QA_SDET, top_n=1), seen)
    assert len(picked) == 1
    assert set(seen) == {"https://q/0", "https://q/1", "https://q/2"}
