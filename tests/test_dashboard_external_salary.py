import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "dashboard"))

import external_salary as es  # noqa: E402
import rules  # noqa: E402


def test_every_figure_has_a_source_url_and_a_known_group():
    for fig in es.FIGURES:
        assert fig.source.url.startswith("https://")
        assert fig.group is None or fig.group in rules.GROUP_LABELS
        assert fig.low_thb is not None or fig.high_thb is not None


def test_range_text_forms():
    src = es.JOBTHAI
    assert es.range_text(es.Figure("a", None, True, 19_500, 28_110, src)) == "19,500 – 28,110"
    assert es.range_text(es.Figure("a", None, True, None, 80_000, src)) == "สูงสุดราว 80,000"
    assert es.range_text(es.Figure("a", None, True, 45_000, None, src)) == "45,000 ขึ้นไป"
    assert es.range_text(es.Figure("a", None, True, 78_910, 78_910, src)) == "78,910"


def test_figures_for_group_keeps_all_it_rows_and_drops_other_groups():
    rows = es.figures_for("data_ai", entry_first=False)
    assert {f.group for f in rows} == {None, "data_ai"}
    assert any(f.group is None for f in rows)


def test_figures_for_unknown_group_shows_only_all_it_rows():
    assert all(f.group is None for f in es.figures_for("iot", entry_first=False))


def test_entry_first_puts_new_grad_figures_on_top():
    rows = es.figures_for("software_dev", entry_first=True)
    flags = [f.entry for f in rows]
    assert flags == sorted(flags, reverse=True)
    assert len(rows) == len(es.figures_for("software_dev", entry_first=False))
