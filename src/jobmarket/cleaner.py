"""Cleaner: Thai filter, HTML -> text, language, salary, contact stripping (FR-2.x).

Pure functions so they are easy to test. The pipeline applies them to each JobPosting
before it is written to the clean `postings` table.
"""

import hashlib
import re
from html import unescape
from html.parser import HTMLParser

from jobmarket.models import JobPosting

# --- Thailand filter (FR-2.1) ---------------------------------------------------------
THAI_PLACE = re.compile(
    r"thailand|bangkok|chiang ?mai|phuket|khon kaen|rayong|chon ?buri|pattaya|nonthaburi"
    r"|samut prakan|pathum thani|ayutthaya|\bTH\b|กรุงเทพ|ประเทศไทย",
    re.I,
)
# Sources that are already filtered to Thailand server-side
THAI_ONLY_SOURCES = {"smartrecruiters", "workable_search"}


def is_thailand(p: JobPosting) -> bool:
    if THAI_PLACE.search(p.location or ""):
        return True
    return p.source_system in THAI_ONLY_SOURCES


# --- HTML -> text (FR-2.2) ------------------------------------------------------------
BLOCK_TAGS = {"p", "div", "br", "li", "ul", "ol", "h1", "h2", "h3", "h4", "h5", "tr", "section"}


class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self._skip += 1
        elif tag in BLOCK_TAGS:
            self.parts.append("\n")
        if tag == "li":
            self.parts.append("- ")

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self._skip = max(0, self._skip - 1)
        elif tag in BLOCK_TAGS:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self._skip:
            self.parts.append(data)


def html_to_text(html: str) -> str:
    if not html:
        return ""
    parser = _TextExtractor()
    parser.feed(unescape(html) if "&lt;" in html else html)
    text = "".join(parser.parts).replace("\xa0", " ")
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in text.splitlines()]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


THAI_CHAR = re.compile(r"[\u0E00-\u0E7F]")
LATIN_CHAR = re.compile(r"[A-Za-z]")


def detect_language(text: str) -> str | None:
    """'th' when Thai letters are at least 30% of letters, else 'en'. None if empty."""
    th, en = len(THAI_CHAR.findall(text)), len(LATIN_CHAR.findall(text))
    if th + en == 0:
        return None
    return "th" if th / (th + en) >= 0.3 else "en"


# --- Contact stripping (PDPA rule in CLAUDE.md) ----------------------------------------
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")
PHONE = re.compile(r"(?<!\d)(\+?66[\s-]?|0)\d{1,2}[\s-]?\d{3}[\s-]?\d{3,4}(?!\d)")
LINE_ID = re.compile(r"(line\s*(id)?\s*[:：]\s*)@?[\w.-]+", re.I)
CONTACT_LINE = re.compile(
    r"^.*\b(contact (person|us)|recruiter|hr contact|ติดต่อ|ผู้ประสานงาน)\b.*$", re.I | re.M
)


def strip_contacts(text: str) -> str:
    text = CONTACT_LINE.sub("[contact removed]", text)
    text = EMAIL.sub("[email]", text)
    text = LINE_ID.sub(r"\1[line id]", text)
    return PHONE.sub("[phone]", text)


# --- Salary (FR-2.3) ------------------------------------------------------------------
NUM = r"(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)\s*(k|K)?"
THB_RANGE = re.compile(
    rf"(?:THB|฿|บาท)?\s*{NUM}\s*(?:-|–|to|ถึง)\s*(?:THB|฿)?\s*{NUM}\s*(THB|฿|บาท|baht)?", re.I
)
THB_HINT = re.compile(r"THB|฿|บาท|baht", re.I)
YEARLY = re.compile(r"per year|/ ?year|annual|yearly|ต่อปี|/ ?ปี|\bp\.?a\.?\b", re.I)


def _amount(num: str, k: str | None) -> float:
    v = float(num.replace(",", ""))
    return v * 1000 if k else v


def parse_salary_thb(text: str | None) -> tuple[float | None, float | None]:
    """Monthly THB range from text that clearly states THB. Anything else -> (None, None).

    Other currencies are left NULL on purpose: converting would mean picking an FX rate,
    and the rule is never to fill salary with a guess.
    """
    if not text or not THB_HINT.search(text):
        return None, None
    m = THB_RANGE.search(text)
    if not m:
        return None, None
    lo, hi = _amount(m[1], m[2]), _amount(m[3], m[4])
    if YEARLY.search(text):
        lo, hi = lo / 12, hi / 12
    if not (5_000 <= lo <= hi <= 2_000_000):  # not a plausible monthly THB salary
        return None, None
    return round(lo, 2), round(hi, 2)


def content_hash(title: str, text: str) -> str:
    return hashlib.sha256(f"{title}\n{text}".encode()).hexdigest()


def normalize_title(title: str) -> str:
    return re.sub(r"\s+", " ", title).strip().lower()


def clean(p: JobPosting) -> dict:
    """Clean-layer fields for one posting (no DB access)."""
    text = strip_contacts(html_to_text(p.description_html))
    salary_source = p.salary_text or text
    lo, hi = parse_salary_thb(salary_source)
    return {
        "title": " ".join(p.title.split()),
        "location": p.location,
        "url": p.url,
        "description_text": text,
        "content_hash": content_hash(p.title, text),
        "language": detect_language(f"{p.title}\n{text}"),
        "department": p.department,
        "employment_type": p.employment_type,
        "seniority_hint": p.seniority_hint,
        "is_remote": p.is_remote,
        "posted_at": p.posted_at,
        "salary_min_thb": lo,
        "salary_max_thb": hi,
        "salary_text": p.salary_text,
    }
