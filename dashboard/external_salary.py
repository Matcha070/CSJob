"""Salary figures from published Thai salary reports, shown when our postings carry too few
salaries to compute a range (PRD risk table: show "ยังไม่พอคำนวณ" and cite external reports).

These are reference numbers, not computed from our data. Each source measures differently,
so rows are never averaged together. Source notes: docs/reports/salary-external-2026.md
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Source:
    name: str
    url: str
    published: str
    method: str


JOBTHAI = Source(
    "JobThai Salary Survey 2026",
    "https://www.dailynews.co.th/news/6117846/",
    "2026",
    "ค่าเฉลี่ยจากประกาศงานบน JobThai ทุกขนาดบริษัท",
)
ADECCO = Source(
    "Adecco Thailand Salary Guide 2026",
    "https://www.adecco.com/en-th/news-events/salaryguide-2026-press-release",
    "ม.ค. 2026",
    "ผลสำรวจบริษัทจัดหางาน (ผู้ตอบแบบสำรวจ 1,500+ คน)",
)
JOBSDB = Source(
    "JobsDB: เงินเดือนเริ่มต้นสายเทค",
    "https://th.jobsdb.com/th/career-advice/article/tech-starting-salary-guide",
    "2026",
    "บทความแนะนำอาชีพ ช่วงกว้าง",
)
LEVELS_FYI = Source(
    "Levels.fyi (Software Engineer, Thailand)",
    "https://www.levels.fyi/t/software-engineer/locations/thailand",
    "ธ.ค. 2026",
    "ผู้ใช้รายงานเอง รวมโบนัสและหุ้น เอียงไปทางบริษัทเทคต่างชาติ",
)


@dataclass(frozen=True)
class Figure:
    label: str
    group: str | None  # role_group key from rules.GROUP_LABELS; None = all IT
    entry: bool  # about new grads / entry level
    low_thb: int | None  # None = "up to high_thb"
    high_thb: int | None  # None = "from low_thb"
    source: Source
    note: str = ""
    roles: tuple[str, ...] = ()  # role_ids (config/roles.yaml) this figure is about


FIGURES = [
    Figure("งานคอมพิวเตอร์/ไอที เด็กจบใหม่ (เฉลี่ย)", None, True, 19_500, 28_110, JOBTHAI),
    Figure("งานคอมพิวเตอร์/ไอที ทุกระดับ (เฉลี่ย)", None, False, 26_896, 39_524, JOBTHAI),
    Figure("ทุกสายงาน ประสบการณ์ ≤ 3 ปี (เฉลี่ย)", None, True, 20_000, 38_000, ADECCO),
    Figure("Data Analyst จบใหม่", "data_ai", True, 30_000, 55_000, JOBSDB, roles=("data_analyst",)),
    Figure(
        "Data Scientist จบใหม่", "data_ai", True, 45_000, None, JOBSDB, roles=("data_scientist",)
    ),
    Figure(
        "Data Scientist / Data Engineer",
        "data_ai",
        False,
        None,
        80_000,
        ADECCO,
        roles=("data_scientist", "data_engineer"),
    ),
    Figure(
        "Cybersecurity / Security Analyst จบใหม่",
        "network_security",
        True,
        40_000,
        70_000,
        JOBSDB,
        roles=("soc_analyst", "security_engineer"),
    ),
    Figure(
        "Software Developer / ERP Consultant",
        "software_dev",
        False,
        None,
        70_000,
        ADECCO,
        roles=("software_developer",),
    ),
    Figure(
        "Software Engineer ทุกระดับ (มัธยฐาน)",
        "software_dev",
        False,
        78_910,
        78_910,
        LEVELS_FYI,
        roles=("software_developer",),
    ),
    Figure(
        "Senior Software Engineer (มัธยฐาน)",
        "software_dev",
        False,
        179_218,
        179_218,
        LEVELS_FYI,
        "จาก 107 ข้อมูล",
        roles=("software_developer",),
    ),
]


def range_text(fig: Figure) -> str:
    """'19,500 – 28,110', 'สูงสุดราว 80,000', '45,000 ขึ้นไป' or '78,910'."""
    if fig.low_thb is None:
        return f"สูงสุดราว {fig.high_thb:,}"
    if fig.high_thb is None:
        return f"{fig.low_thb:,} ขึ้นไป"
    if fig.low_thb == fig.high_thb:
        return f"{fig.low_thb:,}"
    return f"{fig.low_thb:,} – {fig.high_thb:,}"


def figures_for(group: str | None, entry_first: bool) -> list[Figure]:
    """Figures for a role group plus the all-IT ones. entry_first puts new-grad figures on top
    but keeps the rest, so a student still sees where the ceiling is."""
    rows = [f for f in FIGURES if f.group is None or f.group == group]
    if entry_first:
        rows.sort(key=lambda f: not f.entry)  # stable: keeps the order within each part
    return rows


def headline(role_id: str, entry_first: bool) -> Figure:
    """The one figure the salary card shows while our postings can't give a range:
    a figure about this role at the chosen level if there is one, else the all-IT figure
    for that level (JobThai), so every role gets a number with a named source."""
    for pool in (
        [f for f in FIGURES if role_id in f.roles],
        [f for f in FIGURES if f.group is None],
    ):
        for fig in pool:
            if fig.entry == entry_first:
                return fig
    return FIGURES[0]
