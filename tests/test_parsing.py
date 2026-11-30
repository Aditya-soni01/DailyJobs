import datetime as dt

import pytest

from dailyjobs import ats, sources
from dailyjobs.ats import _parse_companies_file, _rewrite_companies_file
from dailyjobs.gemini import parse_annotations
from dailyjobs.util import parse_date, strip_html


@pytest.mark.parametrize("value,expected", [
    ("2026-11-29T10:15:00Z", dt.datetime(2026, 11, 29, 10, 15)),
    ("2026-11-29T10:15:00", dt.datetime(2026, 11, 29, 10, 15)),
    ("2026-11-29", dt.datetime(2026, 11, 29)),
    ("Sun, 29 Nov 2026 10:15:00 +0000", dt.datetime(2026, 11, 29, 10, 15)),
    (1764411300, dt.datetime(2025, 11, 29, 10, 15)),
    (None, None),
    ("", None),
    ("next tuesday", None),
])
def test_parse_date(value, expected):
    assert parse_date(value) == expected


def test_strip_html():
    assert strip_html("<p>Python <b>pytest</b></p>").split() == ["Python", "pytest"]
    assert strip_html(None) == ""


def test_parse_annotations_handles_code_fences():
    reply = '```json\n[{"i": 0, "fit": 82, "why": "strong pytest match"}]\n```'
    assert parse_annotations(reply) == {0: {"i": 0, "fit": 82, "why": "strong pytest match"}}


def test_companies_file_round_trip(tmp_path):
    path = tmp_path / "companies.txt"
    path.write_text("# comment\n\ngreenhouse: Acme \nlever:beta\ngamma\n", encoding="utf-8")
    entries = _parse_companies_file(path)
    assert [(a, s) for _, a, s, _ in entries] == [
        (None, None), (None, None), ("greenhouse", "Acme"), ("lever", "beta"), ("auto", "gamma"),
    ]
    # an auto-detected slug is written back with its detected ATS; other lines stay as-is
    entries[4] = (4, "detected_ashby", "gamma", "detected_ashby:gamma")
    _rewrite_companies_file(entries, path)
    assert path.read_text(encoding="utf-8") == (
        "# comment\n\ngreenhouse: Acme \nlever:beta\ndetected_ashby:gamma\n")


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def raise_for_status(self):
        pass

    def json(self):
        return self.payload


def test_fetch_remoteok_skips_legal_notice_and_normalizes(monkeypatch):
    payload = [
        {"legal": "API terms of use"},
        {"position": "SDET", "company": "Acme", "url": "https://r/1", "tags": ["Python", "QA"],
         "location": "Worldwide", "date": "2026-11-29T10:15:00Z", "description": "pytest"},
    ]
    monkeypatch.setattr(sources.requests, "get", lambda *a, **k: FakeResponse(payload))
    jobs = sources.fetch_remoteok()
    assert jobs == [{
        "title": "SDET", "company": "Acme", "url": "https://r/1", "tags": ["python", "qa"],
        "location": "Worldwide", "posted": dt.datetime(2026, 11, 29, 10, 15),
        "description": "pytest", "source": "RemoteOK",
    }]


@pytest.mark.parametrize("categories,expected", [
    ({"location": "Remote - India"}, "Remote - India"),          # no allLocations key
    ({"location": "San Francisco", "allLocations": ["San Francisco", "Remote"]}, "San Francisco"),
    ({"location": "", "allLocations": ["Berlin", "Remote"]}, "Berlin"),
    ({}, ""),
])
def test_lever_location_uses_location_then_all_locations(monkeypatch, categories, expected):
    payload = [{"text": "SDET", "hostedUrl": "https://l/1", "categories": categories,
                "createdAt": 1764411300000, "descriptionPlain": "pytest"}]
    monkeypatch.setattr(ats.requests, "get", lambda *a, **k: FakeResponse(payload))
    assert ats._lever_fetch("acme")[0]["location"] == expected
