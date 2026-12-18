"""SmartRecruiters Posting API: https://developers.smartrecruiters.com/docs/posting-api

Listing is filtered to Thailand server-side (country=th). The listing has no
description, so fetch() also reads each posting's detail (jobAd sections) for M2.
"""

import logging

from jobmarket.http import HttpClient, HttpError
from jobmarket.models import JobPosting

SYSTEM = "smartrecruiters"
PAGE = 100
# companyDescription is the same boilerplate on every posting; leave it out
SECTIONS = ("jobDescription", "qualifications", "additionalInformation")
log = logging.getLogger(__name__)


def fetch_detail(token: str, item: dict, client: HttpClient) -> None:
    """Add the posting's jobAd sections to item["jobAd"]; leave it out on error."""
    url = f"https://api.smartrecruiters.com/v1/companies/{token}/postings/{item['id']}"
    try:
        item["jobAd"] = client.get_json(url).get("jobAd") or {}
    except HttpError as e:
        log.warning("smartrecruiters detail failed: %s", e)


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
            break
    for item in out:
        fetch_detail(token, item, client)
    return out


def description_html(item: dict) -> str:
    sections = (item.get("jobAd") or {}).get("sections") or {}
    parts = []
    for key in SECTIONS:
        sec = sections.get(key) or {}
        if sec.get("text"):
            parts.append(f"<h3>{sec.get('title') or key}</h3>{sec['text']}")
    return "\n".join(parts)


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
        description_html=description_html(item),
        department=(item.get("department") or {}).get("label"),
        employment_type=(item.get("typeOfEmployment") or {}).get("label"),
        seniority_hint=(item.get("experienceLevel") or {}).get("label"),
        posted_at=item.get("releasedDate"),
        is_remote=bool(loc.get("remote")),
        raw=item,
    )
