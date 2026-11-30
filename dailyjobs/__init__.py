"""DailyJobs: a daily remote-job digest that runs on GitHub Actions.

Modules:
    config       network timeouts, file names, freshness windows
    profiles     who the digest is for (search terms, recipients, prompts)
    sources      public job boards (JSON APIs + RSS)
    ats          company career pages via public ATS APIs (companies.txt)
    eligibility  "can this remote job be worked from India?" filter
    scoring      de-duplication, relevance scoring, ranking
    state        seen-job history so nothing is emailed twice
    gemini       optional Gemini re-rank with a one-line "why it fits"
    digest       HTML / plain-text digest and Gmail SMTP delivery
    pipeline     fetch once, then run every profile; CLI entry point
"""
