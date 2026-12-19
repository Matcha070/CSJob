"""Pieces every page shows: the data bar and low-data warnings."""

import pandas as pd
import streamlit as st

import rules
from data import load


def info_row() -> pd.Series:
    return load("mart_data_info").iloc[0]


def show_data_bar(posting_count: int, quarters: list[str]) -> None:
    st.caption(rules.data_bar(posting_count, quarters, info_row()["last_run_at"]))


def warn_if_low(posting_count: int, what: str = "") -> None:
    msg = rules.low_data_warning(posting_count)
    if msg:
        prefix = f"{what}: " if what else ""
        st.warning(f"{prefix}{msg} (มี {posting_count:,} ประกาศ น้อยกว่า {rules.MIN_POSTINGS})")


def pct(share: float | None) -> str:
    return "–" if share is None or pd.isna(share) else f"{share:.0%}"
