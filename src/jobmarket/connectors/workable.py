"""Workable job search (jobs.workable.com), filtered to Thailand.

The per-company API (apply.workable.com) answers 429 from CI-like hosts, so we read
the public search once per run; it covers every Workable employer with Thai jobs.
The company comes from each item, not from companies.yaml.
"""

import time

from jobmarket.http import HttpClient, HttpError
from jobmarket.models import JobPosting

SYSTEM = "workable_search"
MAX_PAGES = 50
PAGE_DELAY = 4.0
# The search answers 429 often and at random (Retry-After: 0), even when paged slowly,
# so each page gets its own patient retry on top of the client's.
PAGE_TRIES = 6
PAGE_RETRY_WAIT = 30.0


def _get_page(client: HttpClient, params: dict) -> dict:
    for attempt in range(PAGE_TRIES):
        try:
            return client.get_json("https://jobs.workable.com/api/v1/jobs", params)
        except HttpError as e:
            if e.status != 429 or attempt == PAGE_TRIES - 1:
                raise
            time.sleep(PAGE_RETRY_WAIT)
    raise AssertionError("unreachable")


def fetch(token: str, client: HttpClient) -> list[dict]:
    """token is the location filter, normally "Thailand"."""
    out: list[dict] = []
    page_token = None
    for _ in range(MAX_PAGES):
        params = {"location": token}
        if page_token:
            params["pageToken"] = page_token
        data = _get_page(client, params)
        out += data.get("jobs", [])
        page_token = data.get("nextPageToken")
        if not page_token or not data.get("jobs"):
            break
        time.sleep(PAGE_DELAY)
    return out


def parse(item: dict, company_name: str | None = None) -> JobPosting:
    loc = item.get("location") or {}
    places = [p for p in item.get("locations") or [] if p != "TELECOMMUTE"]
    if not places:
        places = [", ".join(x for x in (loc.get("city"), loc.get("countryName")) if x)]
    return JobPosting(
        source_system=SYSTEM,
        source_job_id=item["id"],
        company_name=company_name or (item.get("company") or {}).get("title", "").strip(),
        title=item["title"].strip(),
        location=" | ".join(places),
        url=item.get("url"),
        description_html=(item.get("description") or "") + (item.get("requirementsSection") or ""),
        employment_type=item.get("employmentType"),
        posted_at=item.get("created"),
        is_remote=item.get("workplace") == "remote"
        or "TELECOMMUTE" in (item.get("locations") or []),
        raw=item,
    )
