"""Display rules from PRD section 8 and CLAUDE.md, kept free of Streamlit so they can be tested.

- fewer than 20 postings: show a low-data warning
- fewer than 10 postings with a salary: show no salary figure
- up/down arrow only when the share moved more than 5 points and both quarters have >= 20 postings
"""

from collections.abc import Iterable
from datetime import datetime
from statistics import quantiles

MIN_POSTINGS = 20
MIN_SALARY_POSTINGS = 10
ARROW_POINTS = 5.0

LOW_DATA_WARNING = "ข้อมูลน้อย ตีความด้วยความระวัง"
SALARY_NOT_ENOUGH = "ยังไม่พอคำนวณ"

LEVELS = ["intern", "entry", "mid", "senior", "unknown"]
DEFAULT_LEVELS = ["intern", "entry"]
LEVEL_LABELS = {
    "intern": "ฝึกงาน (intern)",
    "entry": "จบใหม่ / 0–2 ปี (entry)",
    "mid": "mid",
    "senior": "senior",
    "unknown": "ไม่ระบุระดับ",
}
GROUP_LABELS = {
    "data_ai": "Data & AI",
    "network_security": "Network & Security",
    "software_dev": "Software Development",
    "iot": "IoT",
    "other": "อื่นๆ",
}


def low_data_warning(posting_count: int) -> str | None:
    """Warning text when a group has fewer than MIN_POSTINGS postings, else None."""
    return LOW_DATA_WARNING if posting_count < MIN_POSTINGS else None


def salary_range(values: Iterable[float | None]) -> tuple[float, float, float] | None:
    """(p25, median, p75) of the stated salaries, or None below MIN_SALARY_POSTINGS.

    Missing salaries (None) are left out, never filled in."""
    stated = sorted(float(v) for v in values if v is not None)
    if len(stated) < MIN_SALARY_POSTINGS:
        return None
    p25, median, p75 = quantiles(stated, n=4, method="inclusive")
    return p25, median, p75


def trend_arrow(
    share: float,
    prev_share: float | None,
    posting_count: int,
    prev_posting_count: int | None,
) -> str:
    """'▲' or '▼' when the share (0–1) moved more than ARROW_POINTS percentage points
    and both quarters have at least MIN_POSTINGS postings; '' otherwise."""
    if prev_share is None or prev_posting_count is None:
        return ""
    if posting_count < MIN_POSTINGS or prev_posting_count < MIN_POSTINGS:
        return ""
    change = round((share - prev_share) * 100, 6)  # avoid 5.000000000000004
    if change > ARROW_POINTS:
        return "▲"
    if change < -ARROW_POINTS:
        return "▼"
    return ""


def previous_quarter(quarter: str) -> str:
    """'2027-Q1' -> '2026-Q4'."""
    year, q = quarter.split("-Q")
    y, n = int(year), int(q)
    return f"{y - 1}-Q4" if n == 1 else f"{y}-Q{n - 1}"


def share_text(count: int, total: int) -> str:
    """'45% (9/20)' so every percentage shows the count behind it."""
    if total == 0:
        return "–"
    return f"{count / total:.0%} ({count:,}/{total:,})"


def data_bar(posting_count: int, quarters: list[str], updated_at: datetime | None) -> str:
    """The line every page shows: how many postings, which period, last update."""
    if not quarters:
        period = "–"
    elif len(quarters) == 1 or quarters[0] == quarters[-1]:
        period = f"ไตรมาส {quarters[0]}"
    else:
        period = f"ไตรมาส {quarters[0]} ถึง {quarters[-1]}"
    updated = updated_at.strftime("%Y-%m-%d") if updated_at else "–"
    return (
        f"คำนวณจาก {posting_count:,} ประกาศ · {period} "
        f"(นับตามวันที่เห็นประกาศครั้งแรก) · อัปเดตล่าสุด {updated}"
    )
