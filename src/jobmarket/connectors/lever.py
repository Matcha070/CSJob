"""Lever Postings API: https://github.com/lever/postings-api"""

from jobmarket.http import HttpClient
from jobmarket.models import JobPosting

SYSTEM = "lever"


def fetch(token: str, client: HttpClient) -> list[dict]:
    return client.get_json(f"https://api.lever.co/v0/postings/{token}", {"mode": "json"})


def _salary(item: dict) -> str | None:
    s = item.get("salaryRange")
    if not s:
        return None
    return f"{s.get('min')}-{s.get('max')} {s.get('currency', '')} {s.get('interval', '')}".strip()


def parse(item: dict, company_name: str) -> JobPosting:
    cat = item.get("categories") or {}
    places = [cat.get("location") or ""] + list(cat.get("allLocations") or [])
    places = list(dict.fromkeys(p for p in places if p))
    parts = [item.get("description") or "", item.get("additional") or ""]
    parts += [
        f"<h3>{x.get('text', '')}</h3>{x.get('content', '')}" for x in item.get("lists") or []
    ]
    created = item.get("createdAt")
    return JobPosting(
        source_system=SYSTEM,
        source_job_id=item["id"],
        company_name=company_name,
        title=item["text"].strip(),
        location=" | ".join(places + ([item["country"]] if item.get("country") else [])),
        url=item.get("hostedUrl"),
        description_html="\n".join(parts),
        department=cat.get("department") or cat.get("team"),
        employment_type=cat.get("commitment"),
        posted_at=_epoch_ms_to_iso(created) if created else None,
        salary_text=_salary(item),
        is_remote=item.get("workplaceType") == "remote",
        raw=item,
    )


def _epoch_ms_to_iso(ms: int) -> str:
    from datetime import UTC, datetime

    return datetime.fromtimestamp(ms / 1000, tz=UTC).isoformat()
