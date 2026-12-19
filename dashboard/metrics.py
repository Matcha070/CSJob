"""Aggregations over the mart tables for any mix of role groups, levels and roles.

Marts store counts, not percentages, so shares here are always sum(skill) / sum(postings)."""

import pandas as pd

from rules import previous_quarter, trend_arrow

SHARED_THRESHOLD = 0.20  # a skill "belongs" to a role when >= 20% of its postings ask for it


def select(
    df: pd.DataFrame,
    groups: list[str] | None = None,
    levels: list[str] | None = None,
    roles: list[str] | None = None,
    quarter: str | None = None,
) -> pd.DataFrame:
    mask = pd.Series(True, index=df.index)
    if groups is not None:
        mask &= df["role_group"].isin(groups)
    if levels is not None:
        mask &= df["seniority"].isin(levels)
    if roles is not None:
        mask &= df["role_id"].isin(roles)
    if quarter is not None:
        mask &= df["quarter"] == quarter
    return df[mask]


def skill_shares(
    role_quarter: pd.DataFrame,
    role_skill: pd.DataFrame,
    quarter: str,
    **filters,
) -> pd.DataFrame:
    """Skill share for the selection in `quarter`, with the previous quarter and arrow.

    Columns: skill_name, skill_category, skill_count, must_count, nice_count, posting_count,
    share, prev_share, prev_posting_count, arrow. Sorted by share, highest first."""
    cols = [
        "skill_name",
        "skill_category",
        "skill_count",
        "must_count",
        "nice_count",
        "posting_count",
        "share",
        "prev_share",
        "prev_posting_count",
        "arrow",
    ]
    n = int(select(role_quarter, quarter=quarter, **filters)["posting_count"].sum())
    if n == 0:
        return pd.DataFrame(columns=cols)
    prev_q = previous_quarter(quarter)
    prev_n = int(select(role_quarter, quarter=prev_q, **filters)["posting_count"].sum())

    def sums(q: str) -> pd.DataFrame:
        return (
            select(role_skill, quarter=q, **filters)
            .groupby(["skill_name", "skill_category"], as_index=False)[
                ["skill_count", "must_count", "nice_count"]
            ]
            .sum()
        )

    cur = sums(quarter)
    cur["posting_count"] = n
    cur["share"] = cur["skill_count"] / n
    if prev_n:
        prev = sums(prev_q)[["skill_name", "skill_count"]].rename(
            columns={"skill_count": "prev_count"}
        )
        cur = cur.merge(prev, on="skill_name", how="left")
        cur["prev_share"] = cur["prev_count"].fillna(0) / prev_n
        cur["prev_posting_count"] = prev_n
        cur = cur.drop(columns="prev_count")
    else:
        cur["prev_share"] = None
        cur["prev_posting_count"] = None
    cur["arrow"] = [
        trend_arrow(s, p, n, prev_n if prev_n else None)
        for s, p in zip(cur["share"], cur["prev_share"], strict=True)
    ]
    return (
        cur[cols]
        .sort_values(["share", "skill_name"], ascending=[False, True])
        .reset_index(drop=True)
    )


def fastest_rising(shares: pd.DataFrame, top: int = 5) -> pd.DataFrame:
    """Skills with an up arrow, biggest gain first (empty when the rule allows no arrow)."""
    up = shares[shares["arrow"] == "▲"].copy()
    up["change_points"] = (up["share"] - up["prev_share"]) * 100
    return up.sort_values("change_points", ascending=False).head(top)


def compare_roles(per_role: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Wide table: one row per skill, one share column per role, plus which roles ask for it
    in at least SHARED_THRESHOLD of postings. kind = 'ใช้ร่วมกัน' when every role does,
    'เฉพาะบางอาชีพ' when only some do."""
    wide = None
    for role, df in per_role.items():
        part = df[["skill_name", "share"]].rename(columns={"share": role})
        wide = part if wide is None else wide.merge(part, on="skill_name", how="outer")
    if wide is None or wide.empty:
        return pd.DataFrame(columns=["skill_name", "kind", *per_role])
    roles = list(per_role)
    wide[roles] = wide[roles].fillna(0.0)
    strong = wide[roles] >= SHARED_THRESHOLD
    wide = wide[strong.any(axis=1)].copy()
    strong = strong.loc[wide.index]
    wide["kind"] = ["ใช้ร่วมกัน" if row.all() else "เฉพาะบางอาชีพ" for _, row in strong.iterrows()]
    wide["max_share"] = wide[roles].max(axis=1)
    wide = wide.sort_values(["kind", "max_share"], ascending=[False, False])
    return wide[["skill_name", "kind", *roles]].reset_index(drop=True)
