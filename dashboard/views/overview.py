"""Page 1: market overview."""

import pandas as pd
import streamlit as st

import metrics
import rules
from common import card, pct, show_data_bar, warn_if_low
from data import load


def render(f) -> None:
    st.title("ภาพรวมตลาด")
    rq = load("mart_role_quarter")
    sel = metrics.select(rq, groups=f.groups, levels=f.levels, quarter=f.quarter)
    n = int(sel["posting_count"].sum())
    show_data_bar(n, [f.quarter])
    warn_if_low(n)
    if n == 0:
        st.info("ไม่มีประกาศตามตัวกรองนี้")
        return

    c1, c2, c3 = st.columns(3, border=True)
    c1.metric("ประกาศ", f"{n:,}")
    c2.metric("อาชีพที่มีประกาศ", f"{sel['role_id'].nunique():,}")
    c3.metric("ยังเปิดรับอยู่", f"{int(sel['open_count'].sum()):,}")

    left, right = st.columns(2, border=True)
    with left:
        st.subheader("จำนวนประกาศต่อกลุ่มอาชีพ")
        by_group = sel.groupby("role_group", as_index=False)["posting_count"].sum()
        by_group["กลุ่ม"] = by_group["role_group"].map(rules.GROUP_LABELS)
        st.bar_chart(
            by_group,
            x="กลุ่ม",
            y="posting_count",
            y_label="ประกาศ",
            horizontal=True,
            sort="-posting_count",
        )
    with right:
        st.subheader("จำนวนประกาศต่ออาชีพ")
        by_role = sel.groupby("role_name", as_index=False)["posting_count"].sum()
        st.bar_chart(
            by_role,
            x="role_name",
            y="posting_count",
            x_label="",
            y_label="ประกาศ",
            horizontal=True,
            sort="-posting_count",
        )

    with card("trend"):
        st.subheader("จำนวนประกาศตามไตรมาส")
        trend = (
            metrics.select(rq, groups=f.groups, levels=f.levels)
            .groupby(["quarter", "role_group"], as_index=False)["posting_count"]
            .sum()
        )
        if trend["quarter"].nunique() < 2:
            st.info("ยังมีข้อมูลไม่ครบ 2 ไตรมาส จึงยังไม่แสดงเทรนด์")
        else:
            trend["กลุ่ม"] = trend["role_group"].map(rules.GROUP_LABELS)
            st.bar_chart(trend, x="quarter", y="posting_count", color="กลุ่ม", y_label="ประกาศ")
            st.caption(f"ไตรมาส {f.quarters[0]} ถึง {f.quarters[-1]}")

    shares = metrics.skill_shares(
        rq, load("mart_role_skill_quarter"), f.quarter, groups=f.groups, levels=f.levels
    )
    left, right = st.columns(2, border=True)
    with left:
        st.subheader("ทักษะ 10 อันดับแรก")
        st.caption(f"% ของ {n:,} ประกาศที่ขอทักษะนั้น")
        top = shares.head(10).copy()
        top["percent"] = top["share"] * 100
        st.bar_chart(
            top,
            x="skill_name",
            y="percent",
            x_label="",
            y_label="% ของประกาศ",
            horizontal=True,
            sort="-percent",
        )
    with right:
        st.subheader("ทักษะที่เพิ่มขึ้นเร็วที่สุด")
        prev_q = rules.previous_quarter(f.quarter)
        rising = metrics.fastest_rising(shares)
        if rising.empty:
            st.info(
                f"ยังไม่มีทักษะที่ผ่านเกณฑ์ (เพิ่มเกิน {rules.ARROW_POINTS:.0f} จุดจาก {prev_q} "
                f"และทั้งสองไตรมาสมีอย่างน้อย {rules.MIN_POSTINGS} ประกาศ)"
            )
        else:
            st.dataframe(
                pd.DataFrame(
                    {
                        "ทักษะ": rising["skill_name"],
                        f.quarter: rising["share"].map(pct),
                        prev_q: rising["prev_share"].map(pct),
                        "เปลี่ยน (จุด)": rising["change_points"].map(lambda v: f"+{v:.0f}"),
                    }
                ),
                hide_index=True,
            )
