"""Page 2: one role in depth."""

import pandas as pd
import streamlit as st

import external_salary
import metrics
import rules
from common import card, pct, show_data_bar, warn_if_low
from data import load


def role_options(rq: pd.DataFrame, groups: list[str]) -> dict[str, str]:
    """role_id -> name for roles in the chosen groups, most postings first."""
    totals = (
        rq[rq["role_group"].isin(groups)]
        .groupby(["role_id", "role_name"], as_index=False)["posting_count"]
        .sum()
        .sort_values(["posting_count", "role_name"], ascending=[False, True])
    )
    return dict(zip(totals["role_id"], totals["role_name"], strict=True))


def render(f) -> None:
    st.title("เจาะอาชีพ")
    rq = load("mart_role_quarter")
    options = role_options(rq, f.groups)
    if not options:
        st.info("ไม่มีอาชีพในกลุ่มที่เลือก")
        return
    role_id = st.selectbox("อาชีพ", list(options), format_func=options.get, key="role")
    sel = metrics.select(rq, roles=[role_id], levels=f.levels, quarter=f.quarter)
    n = int(sel["posting_count"].sum())
    show_data_bar(n, [f.quarter])
    warn_if_low(n)
    if n == 0:
        st.info("ไม่มีประกาศของอาชีพนี้ตามตัวกรอง")
        return

    with card("skills"):
        st.subheader("ทักษะที่ประกาศขอ")
        prev_q = rules.previous_quarter(f.quarter)
        st.caption(
            f"% ของ {n:,} ประกาศ · ลูกศร ▲▼ เมื่อเปลี่ยนเกิน {rules.ARROW_POINTS:.0f} จุดจาก {prev_q} "
            f"และทั้งสองไตรมาสมีอย่างน้อย {rules.MIN_POSTINGS} ประกาศ · "
            "'ต้องมี' / 'มีแล้วดี' นับเฉพาะประกาศที่แยกไว้ชัด"
        )
        shares = metrics.skill_shares(
            rq, load("mart_role_skill_quarter"), f.quarter, roles=[role_id], levels=f.levels
        )
        table = pd.DataFrame(
            {
                "ทักษะ": (shares["skill_name"] + " " + shares["arrow"]).str.strip(),
                "% ของประกาศ": shares["share"] * 100,
                "ต้องมี": shares["must_count"] / n * 100,
                "มีแล้วดี": shares["nice_count"] / n * 100,
                "จำนวนประกาศ": shares["skill_count"],
                "หมวด": shares["skill_category"],
            }
        )
        if shares["must_count"].sum() + shares["nice_count"].sum() == 0:
            table = table.drop(columns=["ต้องมี", "มีแล้วดี"])
            st.caption("ยังไม่มีประกาศที่แยก 'ต้องมี' / 'มีแล้วดี' ในช่วงนี้")
        st.dataframe(
            table,
            hide_index=True,
            column_config={
                "% ของประกาศ": st.column_config.ProgressColumn(
                    format="%.0f%%", min_value=0, max_value=100
                ),
                "ต้องมี": st.column_config.NumberColumn(format="%.0f%%"),
                "มีแล้วดี": st.column_config.NumberColumn(format="%.0f%%"),
            },
        )

    postings = metrics.select(
        load("mart_postings"), roles=[role_id], levels=f.levels, quarter=f.quarter
    )
    c1, c2, c3 = st.columns(3, border=True)
    with c1:
        st.subheader("เงินเดือน (บาท/เดือน)")
        salary = rules.salary_range(postings["salary_mid_thb"].tolist())
        n_salary = int(postings["salary_mid_thb"].notna().sum())
        entry_first = set(f.levels) <= {"intern", "entry"}
        if salary is None:
            ref = external_salary.headline(role_id, entry_first)
            st.caption(f"อ้างอิงภายนอก: {ref.label}")
            st.markdown(f"### {external_salary.range_text(ref)}")
            st.caption(f"ที่มา: [{ref.source.name}]({ref.source.url}) ({ref.source.published})")
            st.caption(
                f"ประกาศในระบบระบุเงินเดือน {n_salary:,} รายการ ยังไม่ถึง "
                f"{rules.MIN_SALARY_POSTINGS} จึง{rules.SALARY_NOT_ENOUGH}เอง ดูแหล่งอื่นในกล่องด้านล่าง"
            )
        else:
            p25, median, p75 = salary
            st.metric("มัธยฐาน", f"{median:,.0f}")
            st.write(f"P25 {p25:,.0f} · P75 {p75:,.0f}")
            st.caption(
                f"จาก {n_salary:,} ประกาศที่ระบุเงินเดือน (ต้องมีอย่างน้อย {rules.MIN_SALARY_POSTINGS})"
            )
    with c2:
        st.subheader("ขอภาษาอังกฤษ")
        known = int(sel["english_known_count"].sum())
        yes = int(sel["english_required_count"].sum())
        st.metric("ขอภาษาอังกฤษ", pct(yes / known) if known else "–")
        st.caption(f"จาก {known:,} ประกาศที่ระบุเรื่องภาษา")
    with c3:
        st.subheader("รูปแบบการทำงาน")
        known = int(sel["work_mode_known_count"].sum())
        if known:
            for label, col in [
                ("onsite", "onsite_count"),
                ("hybrid", "hybrid_count"),
                ("remote", "remote_count"),
            ]:
                st.write(f"{label}: {rules.share_text(int(sel[col].sum()), known)}")
        else:
            st.write("–")
        st.caption(f"จาก {known:,} ประกาศที่ระบุรูปแบบการทำงาน")

    if salary is None:
        group = rq.loc[rq["role_id"] == role_id, "role_group"].iloc[0]
        show_external_salary(group, entry_first)

    with card("latest"):
        st.subheader("ประกาศล่าสุด")
        latest = postings[postings["is_open"]].sort_values("first_seen", ascending=False).head(5)
        if latest.empty:
            st.write("ไม่มีประกาศที่ยังเปิดรับ")
        else:
            st.dataframe(
                pd.DataFrame(
                    {
                        "ตำแหน่ง": latest["title"],
                        "บริษัท": latest["company_name"],
                        "ระดับ": latest["seniority"],
                        "เห็นครั้งแรก": latest["first_seen"].dt.strftime("%Y-%m-%d"),
                        "ลิงก์": latest["url"],
                    }
                ),
                hide_index=True,
                column_config={"ลิงก์": st.column_config.LinkColumn(display_text="เปิดประกาศ")},
            )


def show_external_salary(group: str, entry_first: bool) -> None:
    """Published salary reports, shown while our postings carry too few salaries."""
    with card("external_salary"):
        st.subheader("อ้างอิงรายงานภายนอก (บาท/เดือน)")
        st.caption("ไม่ได้คำนวณจากประกาศในระบบนี้ แต่ละแหล่งเก็บข้อมูลคนละวิธี ห้ามนำมาเฉลี่ยรวมกัน")
        rows = external_salary.figures_for(group, entry_first)
        st.dataframe(
            pd.DataFrame(
                {
                    "ตำแหน่ง / กลุ่ม": [r.label for r in rows],
                    "เงินเดือน": [external_salary.range_text(r) for r in rows],
                    "แหล่ง": [r.source.name for r in rows],
                    "ช่วงเวลา": [r.source.published for r in rows],
                    "วิธีเก็บข้อมูล": [
                        f"{r.source.method} · {r.note}" if r.note else r.source.method for r in rows
                    ],
                    "ลิงก์": [r.source.url for r in rows],
                }
            ),
            hide_index=True,
            column_config={"ลิงก์": st.column_config.LinkColumn(display_text="เปิดแหล่ง")},
        )
