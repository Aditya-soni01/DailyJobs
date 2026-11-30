#!/usr/bin/env python3
"""Daily remote job digest — entry point.

Kept at the repo root so the GitHub Actions workflow (`python job_hunter.py`)
and local runs work unchanged. The code lives in the `dailyjobs/` package.

    python job_hunter.py --dry-run --limit 20   # local test: no email, no secrets
"""

from dailyjobs.pipeline import main

if __name__ == "__main__":
    main()
