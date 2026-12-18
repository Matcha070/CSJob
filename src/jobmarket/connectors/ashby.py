"""Ashby public job posting API: https://developers.ashbyhq.com/docs/public-job-posting-api"""

from jobmarket.http import HttpClient
from jobmarket.models import JobPosting

SYSTEM = "ashby"


def fetch(token: str, client: HttpClient) -> list[dict]:
    data = client.get_json(
        f"https://api.ashbyhq.com/posting-api/job-board/{token}", {"includeCompensation": "true"}
    )
    return [j for j in data.get("jobs", []) if j.get("isListed", True)]


def parse(item: dict, company_name: str) -> JobPosting:
    addr = (item.get("address") or {}).get("postalAddress") or {}
    places = [item.get("location") or ""]
    places += [x.get("location", "") for x in item.get("secondaryLocations") or []]
    places += [addr.get("addressCountry") or ""]
    comp = (item.get("compensation") or {}).get("compensationTierSummary")
    return JobPosting(
        source_system=SYSTEM,
        source_job_id=item["id"],
        company_name=company_name,
        title=item["title"].strip(),
        location=" | ".join(dict.fromkeys(p for p in places if p)),
        url=item.get("jobUrl"),
        description_html=item.get("descriptionHtml") or "",
        department=item.get("department") or item.get("team"),
        employment_type=item.get("employmentType"),
        posted_at=item.get("publishedAt"),
        salary_text=comp or None,
        is_remote=bool(item.get("isRemote")),
        raw=item,
    )
