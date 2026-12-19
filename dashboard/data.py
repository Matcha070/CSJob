"""Read the mart tables. The dashboard connects as the read-only `dashboard_reader` role,
which can only see schema `mart` (see migrations/admin/dashboard_reader.sql)."""

import os
from decimal import Decimal

import pandas as pd
import psycopg
import streamlit as st

MART_TABLES = {
    "mart_postings",
    "mart_role_quarter",
    "mart_role_skill_quarter",
    "mart_role_salary_quarter",
    "mart_skill_cooccurrence",
    "mart_skill_cross_role",
    "mart_data_info",
    "mart_source_summary",
}


def database_url() -> str:
    """Streamlit secret DASHBOARD_DATABASE_URL, else the env var of the same name,
    else DATABASE_URL (local development only)."""
    try:
        url = st.secrets.get("DASHBOARD_DATABASE_URL")
    except FileNotFoundError:
        url = None
    url = url or os.environ.get("DASHBOARD_DATABASE_URL") or os.environ.get("DATABASE_URL")
    if not url:
        st.error("ยังไม่ได้ตั้งค่า DASHBOARD_DATABASE_URL")
        st.stop()
    return url


@st.cache_data(ttl=3600, show_spinner=False)
def load(table: str) -> pd.DataFrame:
    if table not in MART_TABLES:
        raise ValueError(f"unknown mart table {table}")
    with psycopg.connect(database_url()) as conn:
        cur = conn.execute(f"SELECT * FROM mart.{table}")  # table is whitelisted above
        cols = [d.name for d in cur.description]
        df = pd.DataFrame(cur.fetchall(), columns=cols)
    for col in df.columns:  # numeric -> float so pandas math works
        if df[col].map(lambda v: isinstance(v, Decimal)).any():
            df[col] = df[col].astype(float)
    return df
