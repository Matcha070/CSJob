import pytest

from jobmarket.cleaner import (
    clean,
    detect_language,
    html_to_text,
    is_thailand,
    normalize_title,
    parse_salary_thb,
    strip_contacts,
)
from jobmarket.models import JobPosting


def posting(**kw) -> JobPosting:
    base = dict(
        source_system="greenhouse", source_job_id="1", company_name="X", title="Dev", location=""
    )
    return JobPosting(**(base | kw))


@pytest.mark.parametrize(
    "loc,expected",
    [
        ("Bangkok, Thailand", True),
        ("Delhi | Bangkok", True),
        ("กรุงเทพมหานคร", True),
        ("Singapore", False),
        ("Remote - APAC", False),
        ("Thames, UK", False),
    ],
)
def test_is_thailand(loc, expected):
    assert is_thailand(posting(location=loc)) is expected


def test_thai_only_sources_pass():
    assert is_thailand(posting(source_system="workable_search", location="Remote"))


def test_html_to_text():
    html = "<p>Hello&nbsp;world</p><ul><li>Python</li><li>SQL</li></ul><script>x()</script>"
    assert html_to_text(html) == "Hello world\n\n- Python\n\n- SQL"


def test_html_to_text_double_escaped():
    assert html_to_text("&lt;p&gt;Data &amp;amp; AI&lt;/p&gt;") == "Data & AI"


def test_detect_language():
    assert detect_language("We are hiring a Data Engineer") == "en"
    assert detect_language("รับสมัครวิศวกรข้อมูล ทำงานที่กรุงเทพ Python SQL") == "th"
    assert detect_language("") is None


def test_strip_contacts():
    text = (
        "Send CV to jane.doe@corp.co.th or call 081-234-5678, LINE ID: @janehr\n"
        "Contact person: Jane"
    )
    out = strip_contacts(text)
    assert "jane.doe" not in out and "081" not in out and "janehr" not in out
    assert "Jane" not in out


@pytest.mark.parametrize(
    "text,expected",
    [
        ("Salary 30,000 - 45,000 THB per month", (30000, 45000)),
        ("เงินเดือน 25000-35000 บาท", (25000, 35000)),
        ("฿40k - ฿60k", (40000, 60000)),
        ("THB 600,000 - 840,000 per year", (50000, 70000)),
        ("USD 3,000 - 4,000", (None, None)),  # other currency: never converted
        ("Competitive salary", (None, None)),
        ("2 - 5 years experience, THB office", (None, None)),  # not a salary
        (None, (None, None)),
    ],
)
def test_parse_salary(text, expected):
    assert parse_salary_thb(text) == expected


def test_clean_keeps_missing_salary_null():
    row = clean(posting(description_html="<p>Build APIs in Go</p>"))
    assert row["salary_min_thb"] is None and row["salary_max_thb"] is None
    assert row["language"] == "en"
    assert len(row["content_hash"]) == 64


def test_normalize_title():
    assert normalize_title("  Data   Engineer ") == "data engineer"
