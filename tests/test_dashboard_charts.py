import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "dashboard"))

import charts  # noqa: E402


def data():
    return pd.DataFrame({"role": ["A", "B"], "group": ["x", "y"], "n": [3, 5]})


def test_horizontal_bar_highlights_hovered_bar():
    spec = charts.build_bar_chart(
        data(), "role", "n", category_name="อาชีพ", value_title="ประกาศ", horizontal=True
    ).to_dict()
    (param,) = spec["params"]
    assert param["select"]["on"] == "pointerover"
    assert param["select"]["fields"] == ["role"]
    enc = spec["encoding"]
    assert enc["y"]["field"] == "role" and enc["y"]["sort"] == "-x"
    assert enc["x"]["field"] == "n"
    assert enc["color"]["condition"]["value"] == charts.HIGHLIGHT
    assert enc["color"]["value"] == charts.BAR
    assert enc["tooltip"][0]["title"] == "อาชีพ"
    assert "opacity" not in enc  # other bars keep their colour


def test_stacked_bar_highlights_only_hovered_segment():
    spec = charts.build_bar_chart(
        data(), "role", "n", category_name="อาชีพ", value_title="ประกาศ", color="group"
    ).to_dict()
    assert spec["params"][0]["select"]["fields"] == ["role", "group"]
    enc = spec["encoding"]
    assert enc["x"]["field"] == "role" and enc["y"]["field"] == "n"
    assert enc["color"]["condition"]["value"] == charts.HIGHLIGHT
    assert enc["color"]["field"] == "group"  # the rest keep their group colour
    assert "opacity" not in enc
