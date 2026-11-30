import pytest

from dailyjobs.eligibility import _location_is_locked_out, is_eligible_for_india


def job(location="Remote", title="QA Engineer", description=""):
    return {"location": location, "title": title, "description": description}


@pytest.mark.parametrize("location", [
    "Worldwide", "India", "APAC", "Remote - Anywhere", "India, APAC, Europe",
])
def test_structured_location_allowlist_beats_contradicting_boilerplate(location):
    text = "US only. Must be authorized to work in the US."
    assert is_eligible_for_india(job(location, description=text))


@pytest.mark.parametrize("text", [
    "This role is US only.",
    "Candidates must be authorized to work in the U.S.",   # dotted abbreviation
    "No visa sponsorship available.",
    "Must overlap with EST business hours.",
    "UK only, please.",
])
def test_exclusion_phrases_reject(text):
    assert not is_eligible_for_india(job("Remote", description=text))


def test_remote_in_us_place_in_title_rejects():
    # Greenhouse-style: broad region in the location field, real limit in the title
    assert not is_eligible_for_india(
        job("Remote in AMER", title="QA Engineer (Remote in Louisiana)"))


def test_explicit_work_from_anywhere_overrides_a_us_location():
    assert is_eligible_for_india(
        job("United States", description="You can work from anywhere."))


def test_marketing_words_do_not_make_a_us_role_open():
    assert not is_eligible_for_india(
        job("United States", description="We are a global company with worldwide customers."))


def test_plain_remote_with_no_signals_is_kept():
    assert is_eligible_for_india(job("Remote", description="Build test frameworks."))


@pytest.mark.parametrize("location,expected", [
    ("san francisco, ca", True),
    ("ohio, united states", True),
    ("remote, us", True),
    ("bangalore", False),      # unknown place: ambiguous, so not locked out
    ("remote", False),
])
def test_location_lock_out(location, expected):
    assert _location_is_locked_out(location) is expected
