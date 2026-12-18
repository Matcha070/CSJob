"""Shopee Thailand careers: JSON that careers.shopee.co.th loads from ats.workatsea.com.

No robots.txt on either host. city_ids=31 is Bangkok, the only Thai city listed.
Most Bangkok jobs are logistics (SPX); the cleaner/extractor decides what is tech.
"""

import html

from jobmarket.http import HttpClient
from jobmarket.models import JobPosting

SYSTEM = "careers_page"
API = "https://ats.workatsea.com/ats/api/v1/user/job/list/"
PAGE = 50
DEPARTMENTS = {
    1: "Business Development and Partnerships",
    2: "Cross Border eCommerce",
    3: "Business Intelligence and Data Analytics",
    4: "Data Science",
    5: "Design",
    6: "Engineering and Technology",
    7: "Legal",
    8: "Marketing",
    9: "Operations",
    10: "People",
    11: "Product Management",
    12: "Shopee & Monee Programmes",
    100005: "Compliance",
    100006: "Risk Management",
    100017: "Finance",
    100020: "Shopee COO Office",
    100021: "Regional Buyer Experience",
    100023: "President's Office",
}
LEVELS = {4: "Internship", 1: "Entry Level", 2: "Experienced", 3: "Experienced (Team Lead)"}


def fetch(token: str, client: HttpClient) -> list[dict]:
    out: list[dict] = []
    offset = 0
    while True:
        data = client.get_json(API, {"limit": PAGE, "offset": offset, "city_ids": 31})["data"]
        out += data["job_list"]
        offset += PAGE
        if not data["job_list"] or offset >= data["total_count"]:
            return out


def parse(item: dict, company_name: str) -> JobPosting:
    desc = (item.get("job_description") or "") + (item.get("requirements") or "")
    return JobPosting(
        source_system=SYSTEM,
        source_job_id=str(item["id"]),
        company_name=company_name,
        title=html.unescape(item["job_name"]).strip(),
        location="Bangkok | Thailand",
        url=f"https://careers.shopee.co.th/job-detail/{item['id']}",
        description_html=desc,
        department=DEPARTMENTS.get(item.get("department_id")),
        seniority_hint=LEVELS.get(item.get("employment_id")),
        raw=item,
    )
