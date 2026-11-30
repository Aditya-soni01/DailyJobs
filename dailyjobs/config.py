"""Settings shared by every module.

File paths are relative to the repository root, which is the working
directory both locally and in the GitHub Actions workflow.
"""

UA = {"User-Agent": "Mozilla/5.0 (job-digest-bot; personal use)"}
TIMEOUT = 25              # seconds per request to a job board
ATS_TIMEOUT = 15          # shorter per-request timeout for ATS fetches
ATS_WORKERS = 10          # concurrent threads for ATS company fetching
COMPANIES_FILE = "companies.txt"

RECENT_DAYS = 4           # only consider jobs posted within this window
SEEN_TTL_DAYS = 21        # forget jobs after this many days so seen files stay small
