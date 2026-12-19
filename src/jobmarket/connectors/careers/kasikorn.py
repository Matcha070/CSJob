"""Kasikorn / KBTG careers (SAP SuccessFactors jobs2web), www.kasikorncareers.com.

robots.txt allows /search/ and /job/. We read the listing pages, then each job page
for its description (M2). The parsing is shared with connectors/jobs2web.py.
"""

import re

from jobmarket.connectors.jobs2web import fetch_site, parse_description, parse_listing
from jobmarket.http import HttpClient
from jobmarket.models import JobPosting

__all__ = ["fetch", "parse", "parse_description", "parse_listing"]

SYSTEM = "careers_page"  # kept (not "jobs2web") so existing postings keep their ids
BASE = "https://www.kasikorncareers.com"
JOB_ID = re.compile(r"/(\d+)/?$")


def fetch(token: str, client: HttpClient) -> list[dict]:
    return fetch_site(BASE, client)


def parse(item: dict, company_name: str) -> JobPosting:
    m = JOB_ID.search(item["path"])
    return JobPosting(
        source_system=SYSTEM,
        source_job_id=m[1] if m else item["path"],
        company_name=company_name,
        title=item["title"],
        location=f"{item['location']} | Thailand" if item["location"] else "Thailand",
        url=BASE + item["path"],
        description_html=item.get("description") or "",
        posted_at=None,  # listing date format varies; first_seen is used instead
        raw=item,
    )
