"""Greenhouse Job Board API: https://developers.greenhouse.io/job-board.html"""

import html

from jobmarket.http import HttpClient
from jobmarket.models import JobPosting

SYSTEM = "greenhouse"


def fetch(token: str, client: HttpClient) -> list[dict]:
    data = client.get_json(
        f"https://boards-api.greenhouse.io/v1/boards/{token}/jobs", {"content": "true"}
    )
    return data.get("jobs", [])


def parse(item: dict, company_name: str) -> JobPosting:
    places = [(item.get("location") or {}).get("name", "")]
    places += [o.get("name", "") for o in item.get("offices") or []]
    depts = [d.get("name") for d in item.get("departments") or [] if d.get("name")]
    return JobPosting(
        source_system=SYSTEM,
        source_job_id=str(item["id"]),
        company_name=company_name,
        title=item["title"].strip(),
        location=" | ".join(p for p in places if p),
        url=item.get("absolute_url"),
        # Greenhouse returns content HTML-escaped once more
        description_html=html.unescape(item.get("content") or ""),
        department=", ".join(depts) or None,
        posted_at=item.get("first_published") or item.get("updated_at"),
        raw=item,
    )
