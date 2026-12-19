import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "dashboard"))

import gap  # noqa: E402


def shares(rows, n=40, prev_n=None):
    """rows: (skill, skill_count, must_count, prev_share or None)"""
    return pd.DataFrame(
        [
            {
                "skill_name": s,
                "skill_count": c,
                "must_count": m,
                "posting_count": n,
                "share": c / n,
                "prev_share": p,
                "prev_posting_count": prev_n,
            }
            for s, c, m, p in rows
        ]
    )


def test_growth_needs_previous_quarter_with_enough_postings():
    assert gap.growth(0.5, None, 40, None) is None
    assert gap.growth(0.5, 0.4, 40, 19) is None
    assert gap.growth(0.5, 0.4, 19, 40) is None
    assert gap.growth(0.5, 0.4, 40, 40) == pytest.approx(0.25)


def test_growth_is_clamped():
    assert gap.growth(0.9, 0.1, 40, 40) == 1.0
    assert gap.growth(0.1, 0.0, 40, 40) == 1.0
    assert gap.growth(0.05, 0.5, 40, 40) == -0.5


def test_profile_keeps_top_skills_and_doubles_must_have_weight():
    df = shares([("SQL", 20, 20, None), ("Python", 20, 0, None), ("Excel", 4, 0, None)])
    profile = gap.role_profile(df, top=2)
    assert list(profile["skill_name"]) == ["Python", "SQL"]  # tie on share -> by name
    weights = dict(zip(profile["skill_name"], profile["weight"], strict=True))
    assert weights["SQL"] == pytest.approx(1.0)  # 0.5 share, all must -> x2
    assert weights["Python"] == pytest.approx(0.5)
    assert profile["growth"].isna().all()


def test_profile_of_empty_role_is_empty():
    assert gap.role_profile(shares([])).empty


def test_readiness():
    profile = gap.role_profile(shares([("SQL", 20, 20, None), ("Python", 20, 0, None)]))
    assert gap.readiness(profile, set()) == (0.0, 0, 2)
    score, has, total = gap.readiness(profile, {"SQL", "Docker"})
    assert score == pytest.approx(1.0 / 1.5)
    assert (has, total) == (1, 2)
    assert gap.readiness(profile, {"SQL", "Python"})[0] == pytest.approx(1.0)


def test_recommend_skips_owned_and_ranks_by_share_without_growth():
    da = gap.role_profile(
        shares([("SQL", 30, 0, None), ("Python", 20, 0, None), ("Excel", 10, 0, None)])
    )
    recs = gap.recommend({"Data Analyst": da}, owned={"SQL"})
    assert list(recs["skill_name"]) == ["Python", "Excel"]
    assert recs.loc[0, "role"] == "Data Analyst"
    assert recs.loc[0, "growth"] is None


def test_recommend_uses_growth_when_known():
    rows = [("Python", 20, 0, 0.25), ("Excel", 24, 0, 0.6)]  # Python +100% (clamped), Excel 0%
    da = gap.role_profile(shares(rows, n=40, prev_n=40))
    recs = gap.recommend({"Data Analyst": da}, owned=set())
    assert list(recs["skill_name"]) == ["Python", "Excel"]  # 0.5*2 = 1.0 > 0.6*1
    assert recs.loc[0, "growth"] == pytest.approx(1.0)


def test_recommend_bonus_for_skills_in_several_target_roles():
    da = gap.role_profile(shares([("Excel", 22, 0, None), ("SQL", 20, 0, None)]))
    de = gap.role_profile(shares([("Spark", 10, 0, None), ("SQL", 10, 0, None)]))
    recs = gap.recommend({"Data Analyst": da, "Data Engineer": de}, owned=set())
    first = recs.iloc[0]
    assert first["skill_name"] == "SQL"  # 0.5 * 1.25 beats Excel 0.55
    assert first["role"] == "Data Analyst"  # reason comes from the role where it scores best
    assert first["roles"] == ["Data Analyst", "Data Engineer"]
    assert first["score"] == pytest.approx(0.625)


def test_recommend_limits_to_top():
    rows = [(f"S{i}", 10 - i, 0, None) for i in range(8)]
    recs = gap.recommend({"R": gap.role_profile(shares(rows))}, owned=set(), top=5)
    assert len(recs) == 5


def test_recommend_nothing_left_to_learn():
    profile = gap.role_profile(shares([("SQL", 20, 0, None)]))
    assert gap.recommend({"R": profile}, owned={"SQL"}).empty


def test_reason_shows_count_period_growth_and_roles():
    row = {
        "share": 0.45,
        "skill_count": 17,
        "posting_count": 38,
        "role": "Data Analyst",
        "growth": 0.2,
        "roles": ["Data Analyst", "BI Developer"],
    }
    text = gap.reason(row, "intern + entry", "2026-Q4")
    assert "45% (17/38)" in text
    assert "Data Analyst" in text and "2026-Q4" in text
    assert "+20%" in text
    assert "2 อาชีพ" in text
    row.update(growth=None, roles=["Data Analyst"])
    text = gap.reason(row, "intern + entry", "2026-Q4")
    assert "ไตรมาสก่อน" not in text and "อาชีพที่เลือก" not in text


def test_technical_only_drops_soft_skills_and_languages():
    df = pd.DataFrame(
        {
            "skill_name": ["SQL", "Communication", "English", "Python"],
            "skill_category": ["database_sql", "soft_business", "language", "programming"],
        }
    )
    assert list(gap.technical_only(df)["skill_name"]) == ["SQL", "Python"]
