"""Shared data shapes that every connector returns."""

from dataclasses import dataclass, field
from typing import Any


@dataclass
class JobPosting:
    """One posting as a source returned it, in the common format.

    Connectors only map fields. Filtering (Thailand), HTML cleanup, salary parsing
    and dedup happen in the cleaner, so the raw payload stays as the source sent it.
    """

    source_system: str
    source_job_id: str
    company_name: str
    title: str
    location: str
    url: str | None = None
    description_html: str = ""
    department: str | None = None
    employment_type: str | None = None
    seniority_hint: str | None = None  # level as the source labels it, if any
    posted_at: str | None = None  # ISO date/time from the source; None when not given
    salary_text: str | None = None  # as written by the source; None when not given
    is_remote: bool = False
    raw: dict[str, Any] = field(default_factory=dict)
