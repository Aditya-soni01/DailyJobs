import datetime as dt

from dailyjobs.profiles import PYTHON_DEV, QA_SDET
from dailyjobs.scoring import dedupe, rank, recent_enough, score

NOW = dt.datetime(2026, 11, 30, 12, 0)


def job(title, description="", tags=(), company="Acme", location="Worldwide", posted=NOW):
    return {
        "title": title, "company": company, "tags": list(tags),
        "url": "https://jobs.example/" + title.lower().replace(" ", "-"),
        "location": location, "posted": posted, "description": description,
        "source": "test",
    }


def test_qa_score_is_pinned():
    j = job("Senior QA Automation Engineer", "Python, pytest and Selenium. CI/CD with Jenkins.")
    s = score(j, QA_SDET, now=NOW)
    # title role terms: qa, qa automation, automation engineer -> 3 x 10
    # high skills: python, pytest, selenium -> 3 x 3; medium: ci/cd, jenkins -> 2 x 1.5
    # posted today -> +4
    assert s["score"] == 46.0
    assert {"python", "pytest", "selenium", "jenkins", "ci/cd"} <= set(s["matched_skills"])


def test_role_gate_rejects_unrelated_roles():
    assert score(job("Frontend Developer", "React and TypeScript"), QA_SDET, now=NOW) is None


def test_python_profile_requires_python():
    assert score(job("Backend Engineer", "Go and gRPC"), PYTHON_DEV, now=NOW) is None
    assert score(job("Backend Engineer", "Python and FastAPI"), PYTHON_DEV, now=NOW) is not None


def test_jobs_not_open_to_india_are_gated_out():
    j = job("QA Engineer", "Selenium. This role is US only.", location="Remote")
    assert score(j, QA_SDET, now=NOW) is None


def test_negative_terms_cost_eight_points_each():
    base = score(job("QA Engineer", "Selenium tests"), QA_SDET, now=NOW)["score"]
    junior = score(job("Junior QA Engineer", "Selenium tests"), QA_SDET, now=NOW)["score"]
    assert junior == base - 8


def test_recency_bonus_and_window():
    def s(days):
        return score(job("QA Engineer", posted=NOW - dt.timedelta(days=days)),
                     QA_SDET, now=NOW)["score"]
    assert s(0) - s(10) == 4
    assert s(2) - s(10) == 2
    assert recent_enough(job("x", posted=NOW - dt.timedelta(days=10)), now=NOW) is False
    assert recent_enough(job("x", posted=None), now=NOW) is True   # undated RSS items are kept


def test_score_returns_a_copy_and_leaves_the_raw_job_alone():
    j = job("QA Engineer", "Selenium")
    before = dict(j)
    s = score(j, QA_SDET, now=NOW)
    assert j == before
    assert s is not j


def test_rank_sorts_best_first_and_drops_stale_and_negative_jobs():
    jobs = [
        job("QA Engineer", "Selenium"),
        job("Senior SDET", "Python, pytest, Selenium, Playwright, API testing, Jenkins"),
        job("QA Lead", "Selenium", posted=NOW - dt.timedelta(days=10)),      # too old
        job("QA intern", "Unpaid internship, manual only testing"),          # net negative
    ]
    assert [j["title"] for j in rank(jobs, QA_SDET, now=NOW)] == ["Senior SDET", "QA Engineer"]


def test_dedupe_ignores_case_and_spacing_and_drops_untitled():
    jobs = [
        job("QA  Engineer", company="Acme"),
        job("qa engineer", company=" ACME "),
        job("", company="Acme"),
        job("QA Engineer", company="Other Co"),
    ]
    kept = dedupe(jobs)
    assert [(j["title"], j["company"]) for j in kept] == [("QA  Engineer", "Acme"),
                                                          ("QA Engineer", "Other Co")]
