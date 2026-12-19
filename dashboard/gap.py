"""Skill gap (phase 2, PRD section 10): readiness per target role and what to learn next.

Pure functions over the frames `metrics.skill_shares` returns, so they can be tested without
Streamlit or a database.

- A role's profile is its TOP_SKILLS most-asked skills. Each skill weighs its share of the
  role's postings, and a skill that postings mark "must have" weighs up to twice as much:
  weight = share x (1 + must_count / skill_count).
- Readiness = weight of the skills the student has / weight of the whole profile.
- What to learn: skills in any target role's profile the student lacks, scored
  share x (1 + growth) in the role where it scores best, then x (1 + MULTI_ROLE_BONUS) for every
  other target role whose profile also has it.
- Growth is the relative change in share against the previous quarter, only when both quarters
  have at least rules.MIN_POSTINGS postings (the same rule as the trend arrows), clamped to
  GROWTH_RANGE. Without a usable previous quarter growth is 0 and the ranking is by share.
"""

import pandas as pd

from rules import MIN_POSTINGS

TOP_SKILLS = 20
TOP_RECOMMENDATIONS = 5
MULTI_ROLE_BONUS = 0.25
GROWTH_RANGE = (-0.5, 1.0)
NON_TECH_CATEGORIES = {
    "soft_business",
    "language",
}  # skills.yaml: soft skill / business, human languages

PROFILE_COLUMNS = [
    "skill_name",
    "skill_count",
    "must_count",
    "posting_count",
    "share",
    "growth",
    "weight",
]
RECOMMEND_COLUMNS = [
    "skill_name",
    "score",
    "role",
    "share",
    "skill_count",
    "posting_count",
    "growth",
    "roles",
]


def growth(
    share: float,
    prev_share: float | None,
    posting_count: int,
    prev_posting_count: int | None,
) -> float | None:
    """Relative change in share vs the previous quarter, clamped to GROWTH_RANGE.

    None when there is no previous quarter or either quarter has fewer than MIN_POSTINGS."""
    if prev_share is None or pd.isna(prev_share) or not prev_posting_count:
        return None
    if posting_count < MIN_POSTINGS or prev_posting_count < MIN_POSTINGS:
        return None
    low, high = GROWTH_RANGE
    if prev_share == 0:
        return high
    return max(low, min(high, (share - prev_share) / prev_share))


def technical_only(shares: pd.DataFrame) -> pd.DataFrame:
    """Drop soft skills and human languages, so the profile is technical skills only."""
    return shares[~shares["skill_category"].isin(NON_TECH_CATEGORIES)]


def role_profile(shares: pd.DataFrame, top: int = TOP_SKILLS) -> pd.DataFrame:
    """The role's `top` most-asked skills with growth (None when unknown) and weight."""
    if shares.empty:
        return pd.DataFrame(columns=PROFILE_COLUMNS)
    df = shares.sort_values(["share", "skill_name"], ascending=[False, True]).head(top).copy()
    df["growth"] = [
        growth(s, p, int(n), None if pd.isna(pn) else int(pn))
        for s, p, n, pn in zip(
            df["share"],
            df["prev_share"],
            df["posting_count"],
            df["prev_posting_count"],
            strict=True,
        )
    ]
    must_ratio = (df["must_count"] / df["skill_count"]).fillna(0).clip(0, 1)
    df["weight"] = df["share"] * (1 + must_ratio)
    return df[PROFILE_COLUMNS].reset_index(drop=True)


def readiness(profile: pd.DataFrame, owned: set[str]) -> tuple[float, int, int]:
    """(score 0-1, profile skills the student has, profile size)."""
    total = float(profile["weight"].sum())
    has = profile["skill_name"].isin(owned)
    if total == 0:
        return 0.0, int(has.sum()), len(profile)
    return float(profile.loc[has, "weight"].sum()) / total, int(has.sum()), len(profile)


def recommend(
    profiles: dict[str, pd.DataFrame],
    owned: set[str],
    top: int = TOP_RECOMMENDATIONS,
) -> pd.DataFrame:
    """Skills to learn next across the target roles (role name -> profile), best first.

    `role` is the target role where the skill scores best, and share/skill_count/posting_count/
    growth come from that role so the reason shown is a real number from one group of postings.
    `roles` lists every target role whose profile has the skill."""
    best: dict[str, dict] = {}
    for role, profile in profiles.items():
        for row in profile.itertuples(index=False):
            if row.skill_name in owned:
                continue
            g = 0.0 if row.growth is None or pd.isna(row.growth) else float(row.growth)
            base = float(row.share) * (1 + g)
            entry = best.setdefault(row.skill_name, {"roles": [], "base": -1.0})
            entry["roles"].append(role)
            if base > entry["base"]:
                entry.update(
                    base=base,
                    role=role,
                    share=float(row.share),
                    skill_count=int(row.skill_count),
                    posting_count=int(row.posting_count),
                    growth=None if row.growth is None or pd.isna(row.growth) else row.growth,
                )
    rows = [
        {
            "skill_name": name,
            "score": e["base"] * (1 + MULTI_ROLE_BONUS * (len(e["roles"]) - 1)),
            "role": e["role"],
            "share": e["share"],
            "skill_count": e["skill_count"],
            "posting_count": e["posting_count"],
            "growth": e["growth"],
            "roles": e["roles"],
        }
        for name, e in best.items()
    ]
    if not rows:
        return pd.DataFrame(columns=RECOMMEND_COLUMNS)
    df = pd.DataFrame(rows, columns=RECOMMEND_COLUMNS)
    return (
        df.sort_values(["score", "skill_name"], ascending=[False, True])
        .head(top)
        .reset_index(drop=True)
    )


def reason(row, levels_label: str, quarter: str) -> str:
    """'ถูกขอใน 45% (17/38) ของประกาศ Data Analyst ระดับ intern + entry ไตรมาส 2026-Q4'
    plus growth and how many target roles use it."""
    text = (
        f"ถูกขอใน {row['share']:.0%} ({row['skill_count']:,}/{row['posting_count']:,}) "
        f"ของประกาศ {row['role']} ระดับ {levels_label} ไตรมาส {quarter}"
    )
    g = row["growth"]
    if g is not None and not pd.isna(g):
        text += f" · เทียบไตรมาสก่อน {g:+.0%}"
    if len(row["roles"]) > 1:
        text += f" · ใช้ได้กับ {len(row['roles'])} อาชีพที่เลือก"
    return text
