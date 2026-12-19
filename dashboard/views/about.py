"""Page 4: about the data."""

import streamlit as st

import rules
from common import card
from data import load

# From docs/milestones.md, M2 gate (eval round 8, 2026-12-19, 100 hand-labelled postings)
EVAL = {
    "date": "2026-12-19",
    "role_accuracy": 0.95,
    "level_accuracy": 0.95,
    "skill_precision": 0.917,
    "skill_recall": 0.936,
}


def render() -> None:
    st.title("เกี่ยวกับข้อมูล")
    info = load("mart_data_info").iloc[0]
    sources = load("mart_source_summary").sort_values("tech_posting_count", ascending=False)
    n = int(info["tech_posting_count"])
    quarters = [q for q in (info["first_quarter"], info["last_quarter"]) if q]
    st.caption(rules.data_bar(n, quarters, info["last_run_at"]))

    c1, c2, c3 = st.columns(3, border=True)
    c1.metric("ประกาศสาย tech ทั้งหมด", f"{n:,}")
    c2.metric("ยังเปิดรับ", f"{int(info['open_tech_posting_count']):,}")
    c3.metric("บริษัท", f"{int(info['company_count']):,}")

    with card("sources"):
        st.subheader("แหล่งที่มา")
        st.write(
            "เก็บประกาศสัปดาห์ละครั้งจาก API สาธารณะของระบบรับสมัครงาน (Greenhouse, Lever, "
            "SmartRecruiters, Ashby, Workable) และหน้า careers ของบริษัทไทยที่เปิดให้ดึงได้ "
            "ไม่ดึงจาก JobsDB, JobThai หรือ LinkedIn เพราะข้อตกลงการใช้งานไม่อนุญาต"
        )
        st.dataframe(
            sources.rename(
                columns={
                    "source_system": "ระบบ",
                    "company_count": "บริษัท",
                    "tech_posting_count": "ประกาศ tech",
                }
            ),
            hide_index=True,
        )

    with card("method"):
        st.subheader("วิธีดึงอาชีพ ระดับ และทักษะ")
        st.write(
            "1. จัดอาชีพและระดับจากชื่อตำแหน่งด้วยกฎก่อน ถ้ากำกวมให้ LLM (Typhoon) ตัดสินจากเนื้อหา\n"
            "2. ดึงทักษะด้วยพจนานุกรม (ชื่อหลัก + alias) แล้วให้ LLM หาทักษะที่เหลือ "
            "และแยก 'ต้องมี' กับ 'มีแล้วดี'\n"
            "3. ทักษะใหม่ที่ LLM เจอต้องผ่านการอนุมัติก่อนเข้าพจนานุกรม\n"
            "4. ประกาศหนึ่งรายการนับในไตรมาสที่เห็นครั้งแรกเท่านั้น ประกาศที่เปิดค้างข้ามไตรมาสไม่นับซ้ำ"
        )

    st.subheader("ความแม่นที่วัดได้")
    st.write(f"วัดกับชุดทดสอบ 100 ประกาศที่ติดป้ายเอง (รอบ {EVAL['date']})")
    c1, c2, c3, c4 = st.columns(4, border=True)
    c1.metric("อาชีพ (accuracy)", f"{EVAL['role_accuracy']:.2f}")
    c2.metric("ระดับ (accuracy)", f"{EVAL['level_accuracy']:.2f}")
    c3.metric("ทักษะ (precision)", f"{EVAL['skill_precision']:.2f}")
    c4.metric("ทักษะ (recall)", f"{EVAL['skill_recall']:.2f}")

    with card("limits"):
        st.subheader("ข้อจำกัด")
        st.write(
            f"- ข้อมูลเอียงไปทางบริษัทต่างชาติและบริษัท tech ที่ใช้ระบบรับสมัครงานแบบมี API "
            f"บริษัทไทยขนาดกลางและเล็กที่ประกาศผ่าน JobsDB / JobThai จึงแทบไม่อยู่ในข้อมูล\n"
            f"- ประกาศส่วนใหญ่เป็นภาษาอังกฤษ\n"
            f"- ประกาศที่ระบุเงินเดือนมีน้อยมาก (ตอนนี้ {int(info['salary_posting_count']):,} ประกาศ) "
            f"เงินเดือนจะแสดงเมื่อมีอย่างน้อย {rules.MIN_SALARY_POSTINGS} ประกาศ ไม่เดาค่าที่ไม่ระบุ\n"
            f"- กลุ่มที่มีน้อยกว่า {rules.MIN_POSTINGS} ประกาศจะมีคำเตือน ให้ตีความด้วยความระวัง\n"
            f"- ระดับ 'ไม่ระบุระดับ' คือประกาศที่ทั้งชื่อตำแหน่งและเนื้อหาไม่บอกระดับ"
        )
