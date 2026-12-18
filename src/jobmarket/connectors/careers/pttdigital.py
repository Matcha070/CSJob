"""PTT Digital careers: the search endpoint careers.pttdigital.com uses (no robots.txt)."""

import json

from jobmarket.http import HttpClient
from jobmarket.models import JobPosting

SYSTEM = "careers_page"
API = "https://careers.pttdigital.com/api/Search_position.aspx"
MAX_PAGES = 20


def fetch(token: str, client: HttpClient) -> list[dict]:
    out: list[dict] = []
    for page in range(1, MAX_PAGES + 1):
        query = {"page": str(page), "pageSize": "50", "keyword": ""}
        data = client.post_form_json(API, {"jsonInput": json.dumps(query), "tm": "0"})
        if data.get("status") != "PASS":
            raise ValueError(f"PTT Digital search failed: {data.get('description')}")
        out += data.get("data") or []
        if not data.get("moreFlag"):
            break
    # update_by can hold a staff name; drop it before anything is stored
    return [{k: v for k, v in j.items() if k != "update_by"} for j in out]


def parse(item: dict, company_name: str) -> JobPosting:
    province = item.get("PROVINCE_NAME_ENG") or "Bangkok"
    return JobPosting(
        source_system=SYSTEM,
        source_job_id=str(item["page_id"]),
        company_name=company_name,
        title=" ".join(item["position_name"].split()),
        location=f"{province} | Thailand",
        url=f"https://careers.pttdigital.com/job.aspx?id={item['page_id']}",
        description_html=item.get("page_content_en") or item.get("page_content_th") or "",
        employment_type=item.get("position_jobtype"),
        raw=item,
    )
