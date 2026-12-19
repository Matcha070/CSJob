import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "dashboard"))

import metrics  # noqa: E402


def role_quarter():
    return pd.DataFrame(
        [
            # role, group, level, quarter, postings
            ("data_analyst", "data_ai", "entry", "2026-Q4", 30),
            ("data_analyst", "data_ai", "intern", "2026-Q4", 10),
            ("data_analyst", "data_ai", "senior", "2026-Q4", 50),
            ("data_analyst", "data_ai", "entry", "2026-Q3", 25),
            ("data_analyst", "data_ai", "intern", "2026-Q3", 15),
            ("backend_dev", "software_dev", "entry", "2026-Q4", 20),
        ],
        columns=["role_id", "role_group", "seniority", "quarter", "posting_count"],
    )


def role_skill():
    rows = [
        # role, group, level, quarter, skill, count
        ("data_analyst", "data_ai", "entry", "2026-Q4", "SQL", 24),
        ("data_analyst", "data_ai", "intern", "2026-Q4", "SQL", 8),
        ("data_analyst", "data_ai", "senior", "2026-Q4", "SQL", 50),
        ("data_analyst", "data_ai", "entry", "2026-Q3", "SQL", 20),
        ("data_analyst", "data_ai", "entry", "2026-Q4", "Python", 6),
        ("data_analyst", "data_ai", "entry", "2026-Q3", "Python", 12),
        ("backend_dev", "software_dev", "entry", "2026-Q4", "Python", 10),
        ("backend_dev", "software_dev", "entry", "2026-Q4", "Go", 8),
    ]
    df = pd.DataFrame(
        rows, columns=["role_id", "role_group", "seniority", "quarter", "skill_name", "skill_count"]
    )
    df["skill_category"] = "x"
    df["must_count"] = df["skill_count"]
    df["nice_count"] = 0
    return df


def test_skill_shares_sums_counts_across_levels():
    out = metrics.skill_shares(
        role_quarter(), role_skill(), "2026-Q4", roles=["data_analyst"], levels=["intern", "entry"]
    )
    sql = out.set_index("skill_name").loc["SQL"]
    assert sql["posting_count"] == 40  # 30 entry + 10 intern; senior left out
    assert sql["share"] == (24 + 8) / 40
    assert sql["prev_share"] == 20 / 40
    assert sql["arrow"] == "▲"  # 80% vs 50%, both quarters >= 20 postings
    py = out.set_index("skill_name").loc["Python"]
    assert py["arrow"] == "▼"  # 15% vs 30%
    assert list(out["skill_name"]) == ["SQL", "Python"]


def test_skill_shares_no_arrow_without_previous_quarter():
    out = metrics.skill_shares(role_quarter(), role_skill(), "2026-Q4", roles=["backend_dev"])
    assert set(out["arrow"]) == {""}
    assert out["prev_share"].isna().all()


def test_skill_shares_empty_selection():
    out = metrics.skill_shares(role_quarter(), role_skill(), "2026-Q4", groups=["iot"])
    assert out.empty


def test_fastest_rising_only_up_arrows():
    shares = metrics.skill_shares(
        role_quarter(), role_skill(), "2026-Q4", roles=["data_analyst"], levels=["intern", "entry"]
    )
    assert list(metrics.fastest_rising(shares)["skill_name"]) == ["SQL"]


def test_compare_roles_shared_and_distinct():
    da = pd.DataFrame({"skill_name": ["SQL", "Python"], "share": [0.8, 0.3]})
    be = pd.DataFrame({"skill_name": ["Python", "Go", "SQL"], "share": [0.5, 0.4, 0.05]})
    out = metrics.compare_roles({"DA": da, "BE": be}).set_index("skill_name")
    assert out.loc["Python", "kind"] == "ใช้ร่วมกัน"
    assert out.loc["SQL", "kind"] == "เฉพาะบางอาชีพ"
    assert out.loc["Go", "DA"] == 0.0
