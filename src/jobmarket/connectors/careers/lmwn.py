"""LINE MAN Wongnai careers: JSON that careers.lmwn.com loads (robots.txt allows all)."""

import logging

from jobmarket.http import HttpClient, HttpError
from jobmarket.models import JobPosting

SYSTEM = "careers_page"
API = "https://careers-api.lmwn.com/api/position/"
log = logging.getLogger(__name__)


def fetch(token: str, client: HttpClient) -> list[dict]:
    params = {"locations": "", "employment": "", "department": "", "category": ""}
    params |= {"companies": "", "locale": "en"}
    items = client.get_json(API, params)
    for item in items:  # the listing has no description; read each position (M2)
        try:
            detail = client.get_json(f"{API}{item['id']}/", {"locale": "en"})
            # "description" is the company intro; the job itself is in "content"
            parts = (detail.get("description"), detail.get("content"))
            item["description"] = "\n".join(p for p in parts if p)
        except HttpError as e:
            log.warning("lmwn detail failed: %s", e)
    return items


def parse(item: dict, company_name: str) -> JobPosting:
    places = list(item.get("locations") or [])
    in_korea = any("Pangyo" in p or "Korea" in p for p in places)
    salary = item.get("salary")
    path = f"{item.get('department_route_name', '')}/{item.get('route_name', '')}"
    return JobPosting(
        source_system=SYSTEM,
        source_job_id=str(item["id"]),
        company_name=company_name,
        title=item["title"].strip(),
        location=" | ".join(places + ([] if in_korea else ["Thailand"])),
        url=f"https://careers.lmwn.com/{path}",
        description_html=item.get("description") or "",
        department=item.get("department_name") or item.get("department"),
        employment_type=item.get("employment"),
        salary_text=None if salary in (None, "", "-") else str(salary),
        raw=item,
    )
