"""Page 5 (phase 2): pick target roles and the skills you have, get readiness and what to learn.

No login and nothing stored in the database: the choices live in the page URL
(?role=...&skill=...), so bookmarking the page saves the profile (decision 2026-12-19, M4a)."""

import pandas as pd
import streamlit as st

import gap
import metrics
import rules
from common import card, show_data_bar, warn_if_low
from data import load
from views.role import role_options

MAX_ROLES = 3


def _from_url(key: str, valid) -> list[str]:
    return [v for v in st.query_params.get_all(key) if v in valid]


def render(f) -> None:
    st.title("ทักษะของฉัน")
    st.write(f"เลือกอาชีพที่อยากเป็น 1–{MAX_ROLES} อาชีพ แล้วติ๊กทักษะที่มี เพื่อดูว่าพร้อมแค่ไหน และควรเรียนอะไรต่อ")
    rq = load("mart_role_quarter")
    rs = load("mart_role_skill_quarter")
    options = role_options(rq, f.groups)
    if not options:
        st.info("ไม่มีอาชีพในกลุ่มที่เลือก")
        return
    all_skills = sorted(rs["skill_name"].unique(), key=str.lower)

    chosen = st.multiselect(
        "อาชีพเป้าหมาย",
        list(options),
        default=_from_url("role", options)[:MAX_ROLES],
        format_func=options.get,
        max_selections=MAX_ROLES,
        key="my_roles",
    )
    owned = st.multiselect(
        "ทักษะที่มี (พิมพ์ค้นหาได้)",
        all_skills,
        default=_from_url("skill", set(all_skills)),
        key="my_skills",
    )
    hide_soft = st.checkbox(
        "ซ่อน soft skill และภาษา (ดูเฉพาะทักษะเทคนิค)",
        value=st.query_params.get("soft") != "show",
        key="my_hide_soft",
    )
    params = {"role": chosen, "skill": owned}
    if not hide_soft:
        params["soft"] = "show"
    st.query_params.from_dict(params)
    st.caption(
        "ไม่ต้องล็อกอินและไม่เก็บข้อมูลของคุณ ตัวเลือกอยู่ในลิงก์ของหน้านี้ "
        "bookmark ไว้แล้วกลับมาเปิดจะเห็นของเดิม · รายการทักษะมีเฉพาะที่เคยพบในประกาศ"
    )
    if not chosen:
        st.info("เลือกอาชีพเป้าหมายอย่างน้อย 1 อาชีพ")
        return

    levels_label = " + ".join(f.levels)
    profiles, counts = {}, {}
    for role_id in chosen:
        name = options[role_id]
        counts[name] = int(
            metrics.select(rq, roles=[role_id], levels=f.levels, quarter=f.quarter)[
                "posting_count"
            ].sum()
        )
        shares = metrics.skill_shares(rq, rs, f.quarter, roles=[role_id], levels=f.levels)
        if hide_soft:
            shares = gap.technical_only(shares)
        profiles[name] = gap.role_profile(shares)
    show_data_bar(sum(counts.values()), [f.quarter])
    owned_set = set(owned)

    st.subheader("ความพร้อมต่ออาชีพ")
    st.caption(
        f"เทียบกับทักษะ{'เทคนิค ' if hide_soft else ' '}{gap.TOP_SKILLS} อันดับแรก"
        f"ที่ประกาศระดับ {levels_label} ขอ "
        "ทักษะที่ถูกขอบ่อยมีน้ำหนักมาก และทักษะที่ประกาศระบุว่า 'ต้องมี' นับสูงสุด 2 เท่า"
    )
    cols = st.columns(len(chosen), border=True)
    for col, name in zip(cols, profiles, strict=True):
        with col:
            n = counts[name]
            if n == 0:
                st.metric(name, "–")
                st.caption("ไม่มีประกาศตามตัวกรองนี้")
                continue
            score, has, total = gap.readiness(profiles[name], owned_set)
            st.metric(name, f"{score:.0%}")
            st.caption(f"มี {has}/{total} ทักษะหลัก · จาก {n:,} ประกาศ ไตรมาส {f.quarter}")
            warn_if_low(n)

    with card("next"):
        st.subheader(f"ควรเรียนอะไรต่อ ({gap.TOP_RECOMMENDATIONS} อันดับ)")
        has_prev = any(p["growth"].notna().any() for p in profiles.values())
        st.caption(
            "เรียงตาม % ของประกาศที่ขอ × (1 + อัตราเติบโตจากไตรมาสก่อน) "
            f"และได้คะแนนเพิ่ม {gap.MULTI_ROLE_BONUS:.0%} ต่ออาชีพเป้าหมายที่ใช้ทักษะนั้นเพิ่มอีก 1 อาชีพ"
            + (
                ""
                if has_prev
                else f" · ยังไม่มีข้อมูลไตรมาสก่อนที่มีอย่างน้อย {rules.MIN_POSTINGS} ประกาศ จึงยังไม่คิดอัตราเติบโต"
            )
        )
        recs = gap.recommend(profiles, owned_set)
        if recs.empty:
            st.success("คุณมีทักษะหลักของอาชีพที่เลือกครบแล้ว")
            return
        for i, row in recs.iterrows():
            st.markdown(f"**{i + 1}. {row['skill_name']}**")
            st.caption(gap.reason(row, levels_label, f.quarter))

    with st.expander("ทักษะหลักของแต่ละอาชีพ"):
        for name, profile in profiles.items():
            if profile.empty:
                continue
            st.markdown(f"**{name}** ({counts[name]:,} ประกาศ)")
            st.dataframe(
                pd.DataFrame(
                    {
                        "ทักษะ": profile["skill_name"],
                        "มีแล้ว": profile["skill_name"].isin(owned_set),
                        "% ของประกาศ": profile["share"] * 100,
                        "จำนวนประกาศ": profile["skill_count"],
                    }
                ),
                hide_index=True,
                column_config={
                    "% ของประกาศ": st.column_config.ProgressColumn(
                        format="%.0f%%", min_value=0, max_value=100
                    ),
                },
            )
