"""LINE MAN Wongnai careers: JSON that careers.lmwn.com loads (robots.txt allows all)."""

from jobmarket.http import HttpClient
from jobmarket.models import JobPosting

SYSTEM = "careers_page"
API = "https://careers-api.lmwn.com/api/position/"


def fetch(token: str, client: HttpClient) -> list[dict]:
    params = {"locations": "", "employment": "", "department": "", "category": ""}
    params |= {"companies": "", "locale": "en"}
    return client.get_json(API, params)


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
        department=item.get("department_name") or item.get("department"),
        employment_type=item.get("employment"),
        salary_text=None if salary in (None, "", "-") else str(salary),
        raw=item,
    )
