"""SAP SuccessFactors career sites (jobs2web / "Recruiting Marketing").

Many large Thai companies run their careers site on this, so one connector covers
them all: board_token is the site's host, e.g. "careers.centralgroup.com". We read
the listing pages (/search/?startrow=N), then each job page for its description.
Only add a host after checking its robots.txt allows /search/ and /job/.
"""

import html
import logging
import re

from jobmarket.http import HttpClient, HttpError
from jobmarket.models import JobPosting

SYSTEM = "jobs2web"
ROW = re.compile(r'<tr class="data-row">(.*?)</tr>', re.S)
LINK = re.compile(r'class="jobTitle-link" href="([^"]+)">([^<]+)')
LOC = re.compile(r'class="jobLocation">\s*([^<]*)')
DATE = re.compile(r'class="jobDate">\s*([^<]*)')
TOTAL = re.compile(r"of <b>(\d+)")
JOB_ID = re.compile(r"/(\d+)/?$")
DESC_START = '<span class="jobdescription">'
SPAN_TAG = re.compile(r"<(/?)span\b", re.I)
NAMED_PLACE = re.compile(r"[^\W\d_]", re.U)  # any letter (Latin or Thai)
log = logging.getLogger(__name__)


def parse_description(page: str) -> str:
    """Inner HTML of <span class="jobdescription">, balancing nested spans."""
    start = page.find(DESC_START)
    if start < 0:
        return ""
    start += len(DESC_START)
    depth = 1
    for m in SPAN_TAG.finditer(page, start):
        depth += -1 if m[1] else 1
        if depth == 0:
            return page[start : m.start()].strip()
    return page[start:].strip()


def parse_listing(page: str) -> tuple[list[dict], int]:
    items = []
    for row in ROW.findall(page):
        m = LINK.search(row)
        if not m:
            continue
        loc, date = LOC.search(row), DATE.search(row)
        items.append(
            {
                "path": html.unescape(m[1]),
                "title": html.unescape(m[2]).strip(),
                "location": html.unescape(loc[1]).strip() if loc else "",
                "date": date[1].strip() if date else None,
            }
        )
    total = TOTAL.search(page)
    return items, int(total[1]) if total else len(items)


def fetch_site(base: str, client: HttpClient) -> list[dict]:
    """All postings of one jobs2web site at base (scheme + host), with descriptions."""
    out: dict[str, dict] = {}
    start = 0
    while True:
        items, total = parse_listing(
            client.get_text(f"{base}/search/", {"q": "", "startrow": start})
        )
        for it in items:
            out[it["path"]] = it
        start += len(items)
        if not items or start >= total:
            break
    for it in out.values():
        try:
            it["description"] = parse_description(client.get_text(base + it["path"]))
        except (HttpError, TimeoutError) as e:  # one slow job page should not drop the site
            log.warning("jobs2web detail failed (%s): %s", base, e)
    return list(out.values())


def fetch(token: str, client: HttpClient) -> list[dict]:
    base = f"https://{token}"
    items = fetch_site(base, client)
    for it in items:
        it["base"] = base
    return items


def thai_location(loc: str) -> str:
    """These are Thai companies' sites, but rows often list only a postcode ("10500"),
    "TH, 10260" or nothing. Mark those as Thailand; keep a named place (which may be
    abroad, e.g. "Ho Chi Minh, VN") as listed so the cleaner's Thailand filter decides."""
    if NAMED_PLACE.search(re.sub(r"\bTH\b", "", loc)):
        return loc
    return f"{loc} | Thailand" if loc.strip() else "Thailand"


def parse(item: dict, company_name: str) -> JobPosting:
    m = JOB_ID.search(item["path"])
    return JobPosting(
        source_system=SYSTEM,
        source_job_id=m[1] if m else item["path"],
        company_name=company_name,
        title=item["title"],
        location=thai_location(item["location"]),
        url=item.get("base", "") + item["path"],
        description_html=item.get("description") or "",
        posted_at=None,  # listing date format varies by site; first_seen is used instead
        raw=item,
    )
