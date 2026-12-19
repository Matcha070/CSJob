import sys
from datetime import datetime
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "dashboard"))

import rules  # noqa: E402


def test_low_data_warning_below_20():
    assert rules.low_data_warning(19) == rules.LOW_DATA_WARNING
    assert rules.low_data_warning(20) is None


def test_salary_hidden_below_10_and_missing_values_not_counted():
    assert rules.salary_range([30000] * 9 + [None] * 50) is None


def test_salary_range_quartiles():
    p25, median, p75 = rules.salary_range([10, 20, 30, 40, 50, 60, 70, 80, 90, 100, None])
    assert median == pytest.approx(55)
    assert p25 == pytest.approx(32.5)
    assert p75 == pytest.approx(77.5)


@pytest.mark.parametrize(
    ("share", "prev", "n", "prev_n", "arrow"),
    [
        (0.60, 0.50, 30, 30, "▲"),  # +10 points
        (0.40, 0.50, 30, 30, "▼"),  # -10 points
        (0.54, 0.50, 30, 30, ""),  # +4 points: too small
        (0.55, 0.50, 30, 30, ""),  # exactly 5 points: not "more than 5"
        (0.80, 0.50, 19, 30, ""),  # this quarter under 20 postings
        (0.80, 0.50, 30, 19, ""),  # previous quarter under 20 postings
        (0.80, None, 30, None, ""),  # no previous quarter
    ],
)
def test_trend_arrow(share, prev, n, prev_n, arrow):
    assert rules.trend_arrow(share, prev, n, prev_n) == arrow


def test_previous_quarter():
    assert rules.previous_quarter("2027-Q1") == "2026-Q4"
    assert rules.previous_quarter("2026-Q3") == "2026-Q2"


def test_share_text():
    assert rules.share_text(9, 20) == "45% (9/20)"
    assert rules.share_text(0, 0) == "–"


def test_data_bar_shows_count_period_and_update():
    text = rules.data_bar(1234, ["2026-Q4"], datetime(2026, 12, 19))
    assert "1,234 ประกาศ" in text
    assert "ไตรมาส 2026-Q4" in text
    assert "2026-12-19" in text
    assert "ถึง 2027-Q1" in rules.data_bar(5, ["2026-Q4", "2027-Q1"], None)
