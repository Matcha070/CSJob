"""SmartRecruiters Posting API: https://developers.smartrecruiters.com/docs/posting-api

Listing is filtered to Thailand server-side (country=th). The listing has no
description; M1 keeps the listing only, M2 can fetch details per posting if needed.
"""

from jobmarket.http import HttpClient
from jobmarket.models import JobPosting

SYSTEM = "smartrecruiters"
PAGE = 100


def fetch(token: str, client: HttpClient) -> list[dict]:
    out: list[dict] = []
    offset = 0
    while True:
        data = client.get_json(
            f"https://api.smartrecruiters.com/v1/companies/{token}/postings",
            {"country": "th", "limit": PAGE, "offset": offset},
        )
        out += data.get("content", [])
        offset += PAGE
        if offset >= data.get("totalFound", 0) or not data.get("content"):
            return out


def parse(item: dict, company_name: str) -> JobPosting:
    loc = item.get("location") or {}
    company_id = (item.get("company") or {}).get("identifier", "")
    return JobPosting(
        source_system=SYSTEM,
        source_job_id=str(item["id"]),
        company_name=company_name,
        title=item["name"].strip(),
        location=loc.get("fullLocation") or f"{loc.get('city', '')}, {loc.get('country', '')}",
        url=f"https://jobs.smartrecruiters.com/{company_id}/{item['id']}",
        department=(item.get("department") or {}).get("label"),
        employment_type=(item.get("typeOfEmployment") or {}).get("label"),
        seniority_hint=(item.get("experienceLevel") or {}).get("label"),
        posted_at=item.get("releasedDate"),
        is_remote=bool(loc.get("remote")),
        raw=item,
    )
