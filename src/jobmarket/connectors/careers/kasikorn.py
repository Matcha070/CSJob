"""Kasikorn / KBTG careers (SAP SuccessFactors jobs2web), www.kasikorncareers.com.

robots.txt allows /search/. We read the listing pages only.
"""

import html
import re

from jobmarket.http import HttpClient
from jobmarket.models import JobPosting

SYSTEM = "careers_page"
BASE = "https://www.kasikorncareers.com"
ROW = re.compile(r'<tr class="data-row">(.*?)</tr>', re.S)
LINK = re.compile(r'class="jobTitle-link" href="([^"]+)">([^<]+)')
LOC = re.compile(r'class="jobLocation">\s*([^<]*)')
DATE = re.compile(r'class="jobDate">\s*([^<]*)')
TOTAL = re.compile(r"of <b>(\d+)")
JOB_ID = re.compile(r"/(\d+)/?$")


def parse_listing(page: str) -> tuple[list[dict], int]:
    items = []
    for row in ROW.findall(page):
        m = LINK.search(row)
        if not m:
            continue
        loc, date = LOC.search(row), DATE.search(row)
        items.append(
            {
                "path": m[1],
                "title": html.unescape(m[2]).strip(),
                "location": html.unescape(loc[1]).strip() if loc else "",
                "date": date[1].strip() if date else None,
            }
        )
    total = TOTAL.search(page)
    return items, int(total[1]) if total else len(items)


def fetch(token: str, client: HttpClient) -> list[dict]:
    out: dict[str, dict] = {}
    start = 0
    while True:
        items, total = parse_listing(
            client.get_text(f"{BASE}/search/", {"q": "", "startrow": start})
        )
        for it in items:
            out[it["path"]] = it
        start += len(items)
        if not items or start >= total:
            return list(out.values())


def parse(item: dict, company_name: str) -> JobPosting:
    m = JOB_ID.search(item["path"])
    return JobPosting(
        source_system=SYSTEM,
        source_job_id=m[1] if m else item["path"],
        company_name=company_name,
        title=item["title"],
        location=f"{item['location']} | Thailand" if item["location"] else "Thailand",
        url=BASE + item["path"],
        posted_at=None,  # listing date format varies; first_seen is used instead
        raw=item,
    )
