# DailyJobs: daily remote job digest

[![Tests](https://github.com/Aditya-soni01/DailyJobs/actions/workflows/tests.yml/badge.svg)](https://github.com/Aditya-soni01/DailyJobs/actions/workflows/tests.yml)

A zero-cost bot that emails two digests every morning at **8:00 AM IST**:
remote **QA / SDET** roles and remote **Python developer** roles, filtered to
jobs that can actually be worked from India. It runs entirely on GitHub
Actions, so no laptop needs to be on, and it never emails the same job twice.

## How it works

```
fetch once from every source ──► India-eligibility filter
        │
        ├─► QA/SDET profile:          dedupe → score → drop already-sent → top 35 → Gemini (optional) → email
        └─► Python Developer profile: dedupe → score → drop already-sent → top 25 → Gemini (optional) → email
                                                   │
                     workflow commits seen.json, seen_python.json, companies.txt back to the repo
```

1. **Fetch:** every source is called once per run, and both profiles share the pool.
   A source that fails is logged (and named at the bottom of any digest with matches); the run carries on.
2. **Filter:** a job is dropped unless someone in India can plausibly apply
   (see [India-eligibility](#india-eligibility-filter)).
3. **Score:** pure-Python keyword scoring per profile: role terms in the title,
   skills, penalties for intern/junior/onsite wording, and a recency bonus.
4. **Remember:** each profile keeps a `seen*.json` history (21-day TTL), saved even
   when the email step fails, so a re-run never resends jobs.
5. **Re-rank (optional):** one Gemini free-tier call per profile adds a fit score
   and a one-line "why it fits".
6. **Deliver:** HTML email via Gmail SMTP over SSL; the QA digest's HTML is also
   kept as a workflow artifact.

## Sources

| Kind | Sources |
|---|---|
| Job-board APIs | RemoteOK, Remotive, Arbeitnow, Jobicy, Himalayas, Working Nomads (JSON, with an RSS fallback) |
| RSS feeds | We Work Remotely, NoDesk, Jobspresso, Pangian, Virtual Vocations |
| Company career pages | Greenhouse, Lever, Ashby, Workable, Recruitee, SmartRecruiters, Personio, for the companies listed in `companies.txt` |

None of them needs an API key.

**Why not LinkedIn or Indeed?** Neither offers a free API. Scraping them breaks
their Terms of Service and gets GitHub Actions runner IPs blocked within hours.

## Project layout

```
job_hunter.py          entry point (the workflow runs `python job_hunter.py`)
dailyjobs/
  pipeline.py          fetch once, run each profile, --dry-run / --limit CLI
  profiles.py          who each digest is for: terms, recipient, top N, Gemini prompt
  sources.py           job-board fetchers
  ats.py               company career pages via public ATS APIs + companies.txt
  eligibility.py       "can this be worked from India?" rules
  scoring.py           dedupe, score, rank
  state.py             seen-job history
  gemini.py            optional re-rank
  digest.py            HTML / text digest and Gmail delivery
  config.py, util.py   timeouts, file names, date parsing
tests/                 pytest suite (runs in CI on every push to main and every PR)
companies.txt          ATS companies to pull from
seen.json, seen_python.json   per-profile history, committed by the bot
```

## Setup (~10 minutes)

1. **Fork or clone** this repo. Secrets live in GitHub Actions secrets, never in
   the repo (`.env` is git-ignored).
2. **Gmail App Password:** Google Account → Security → turn on 2-Step
   Verification → **App passwords** → create one. Your normal Gmail password
   won't work.
3. **Gemini key (optional):** aistudio.google.com → **Get API key**. No card
   needed; the bot makes one call per profile per day.
4. **Add repository secrets:** Settings → Secrets and variables → Actions:

   | Secret | Value |
   |---|---|
   | `GMAIL_USER` | Gmail address that sends the digests |
   | `GMAIL_APP_PASSWORD` | the 16-character app password |
   | `MAIL_TO` | QA/SDET digest recipient(s), comma-separated; defaults to `GMAIL_USER` |
   | `PYTHON_MAIL_TO` | Python digest recipient(s); falls back to `MAIL_TO` if empty |
   | `GEMINI_API_KEY` | optional |

5. **Test it:** Actions → **Daily QA/SDET Job Digest** → **Run workflow**. After
   that it runs every day at 02:30 UTC (08:00 IST).

## Local development

```bash
pip install -r requirements.txt -r requirements-dev.txt
python job_hunter.py --dry-run --limit 10   # prints both digests, writes digest*.html
pytest                                      # unit tests, no network needed
```

`--dry-run` never sends email and never updates the `seen*.json` files, so you
can run it as often as you like. (It can still cache a new ATS auto-detection in
`companies.txt`.) Copy `.env.example` to `.env` to try real
sending locally (`pip install python-dotenv` loads it automatically).

## Tuning a profile

Each digest is a `Profile` in `dailyjobs/profiles.py`:

| Field | Effect |
|---|---|
| `role_core` | hard gate: the job needs one of these terms. Each one in the title is +10, in tags +5, in the description up to +4 |
| `required_terms` | hard gate: all must appear (the Python profile requires `python`) |
| `skills_high` / `skills_med` / `nice_to_have` | +3 / +1.5 / +1 per term found |
| `negative` | −8 per term (intern, junior, onsite only, …) |
| `top_n` | max jobs per email (QA 35, Python 25) |
| `gemini_persona` | who Gemini is screening for |

Posted within a day: +4; within 3 days: +2. Jobs older than `RECENT_DAYS` (4)
are skipped; undated jobs are kept. Both settings live in `dailyjobs/config.py`.

**Adding a third digest:** define a new `Profile`, append it to `PROFILES`, add
its recipient secret to the workflow `env`, and add its seen file to the
workflow's `git add` line so the history persists.

## India-eligibility filter

Always on, for every source and profile:

- A structured location of India / APAC / Asia / Worldwide / Anywhere / Global
  is trusted and kept, even if the description has contradicting boilerplate.
- Otherwise the job is dropped if the text restricts it, e.g. "US only",
  "authorized to work in the U.S.", "no visa sponsorship", "must overlap with
  EST hours", or a title like "(Remote in Louisiana)".
- Explicit phrasing such as "work from anywhere" keeps it. Marketing words like
  "global company" don't.
- Finally, a location made only of non-India places ("San Francisco, CA",
  "Ohio, United States") is dropped; unknown places are kept.

## ATS company feed (`companies.txt`)

One company per line:

- `greenhouse:slug`: from `boards.greenhouse.io/<slug>/jobs`
- `lever:slug`: from `jobs.lever.co/<slug>`
- `ashby:slug`: from `jobs.ashbyhq.com/<slug>`
- `workable:`, `recruitee:`, `smartrecruiters:`, `personio:` work the same way
- a bare name (e.g. `stripe`) is probed as greenhouse → lever → ashby; the first
  hit is written back as `detected_<ats>:slug` so later runs skip the probing

Only remote, India-eligible postings are kept from these feeds.

## Known limitations

- Timestamps with a non-UTC offset (e.g. `+05:30`) keep their local time
  instead of being converted to UTC; this can shift the recency bonus by a few hours.
- Every fresh job is marked as seen, including ones ranked below the top-N cut,
  so a long-tail job that didn't make today's email won't appear tomorrow either.

## License

[MIT](LICENSE) © 2026 Aditya Soni
