"""Optional Gemini re-rank (free tier). Skipped when GEMINI_API_KEY is unset."""

import json
import os
import re
import time

import requests

_PROMPT_TAIL = (
    "For each job below, return a JSON array of objects with keys: "
    '"i" (the index), "fit" (0-100 integer), "why" (max 12 words). '
    "Return ONLY the JSON array, no markdown.\n\n"
)


def _gemini_post(url, payload, retries=3):
    """POST to Gemini with exponential backoff on HTTP 429."""
    delay = 1
    for attempt in range(retries):
        r = requests.post(url, headers={"Content-Type": "application/json"},
                          json=payload, timeout=60)
        if r.status_code == 429:
            print(f"[warn] gemini 429 — waiting {delay}s (attempt {attempt + 1})")
            time.sleep(delay)
            delay *= 2
            continue
        r.raise_for_status()
        return r
    raise RuntimeError("Gemini rate-limited after all retries")


def parse_annotations(text):
    """Turn Gemini's reply (a JSON array, sometimes wrapped in ``` fences)
    into {index: {"i", "fit", "why"}}."""
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M).strip()
    return {a["i"]: a for a in json.loads(text)}


def annotate(jobs, profile):
    """Add "fit" (0-100) and "why" to each job and re-sort by fit.
    Any failure leaves the jobs in their keyword-score order."""
    key = os.environ.get("GEMINI_API_KEY")
    if not key or not jobs:
        return jobs
    model = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
    url = (f"https://generativelanguage.googleapis.com/v1beta/models/"
           f"{model}:generateContent?key={key}")

    listing = "\n".join(
        f'{i}. {j["title"]} @ {j["company"]} | skills: {", ".join(j["matched_skills"])}'
        for i, j in enumerate(jobs)
    )
    prompt = profile.gemini_persona + _PROMPT_TAIL + listing
    try:
        r = _gemini_post(url, {"contents": [{"parts": [{"text": prompt}]}]})
        text = r.json()["candidates"][0]["content"]["parts"][0]["text"]
        annotations = parse_annotations(text)
        for i, j in enumerate(jobs):
            a = annotations.get(i, {})
            j["fit"] = a.get("fit")
            j["why"] = a.get("why", "")
        # re-rank by Gemini fit when available
        jobs.sort(key=lambda j: (j.get("fit") is not None, j.get("fit", 0)),
                  reverse=True)
        print(f"[ok]   {profile.gemini_label}: annotated {len(annotations)} jobs")
    except Exception as e:                         # noqa: BLE001
        print(f"[warn] {profile.gemini_label} skipped: {e}")
    return jobs
