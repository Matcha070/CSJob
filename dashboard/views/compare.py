"""Page 3: compare 2-3 roles."""

import streamlit as st

import metrics
import rules
from common import card, show_data_bar
from data import load
from views.role import role_options


def render(f) -> None:
    st.title("เทียบอาชีพ")
    st.write("เลือก 2–3 อาชีพ เพื่อดูว่าทักษะไหนใช้ได้หลายอาชีพ และทักษะไหนเฉพาะทาง")
    rq = load("mart_role_quarter")
    options = role_options(rq, f.groups)
    defaults = [r for r in ("data_analyst", "business_analyst", "data_engineer") if r in options]
    chosen = st.multiselect(
        "อาชีพ",
        list(options),
        default=defaults[:3] if len(defaults) >= 2 else None,
        format_func=options.get,
        max_selections=3,
        key="compare_roles",
    )
    if len(chosen) < 2:
        st.info("เลือกอย่างน้อย 2 อาชีพ")
        return

    rs = load("mart_role_skill_quarter")
    per_role, counts = {}, {}
    for role_id in chosen:
        name = options[role_id]
        counts[name] = int(
            metrics.select(rq, roles=[role_id], levels=f.levels, quarter=f.quarter)[
                "posting_count"
            ].sum()
        )
        per_role[name] = metrics.skill_shares(rq, rs, f.quarter, roles=[role_id], levels=f.levels)
    show_data_bar(sum(counts.values()), [f.quarter])
    st.caption(" · ".join(f"{name} {n:,} ประกาศ" for name, n in counts.items()))
    low = [f"{name} ({n:,})" for name, n in counts.items() if rules.low_data_warning(n)]
    if low:
        st.warning(
            f"{rules.LOW_DATA_WARNING}: {', '.join(low)} มีน้อยกว่า {rules.MIN_POSTINGS} ประกาศ"
        )

    table = metrics.compare_roles(per_role)
    if table.empty:
        st.info("ยังไม่มีทักษะที่ขอในอย่างน้อย 20% ของประกาศของอาชีพใดเลย")
        return
    with card("compare"):
        st.caption(
            f"แสดงทักษะที่อย่างน้อย 1 อาชีพขอใน ≥ {metrics.SHARED_THRESHOLD:.0%} ของประกาศ · "
            "'ใช้ร่วมกัน' คือทุกอาชีพที่เลือกขอถึงเกณฑ์นี้"
        )
        names = list(per_role)
        shown = table.copy()
        shown[names] = shown[names] * 100
        st.dataframe(
            shown.rename(columns={"skill_name": "ทักษะ", "kind": "ประเภท"}),
            hide_index=True,
            column_config={
                name: st.column_config.ProgressColumn(
                    f"{name} (%)", format="%.0f%%", min_value=0, max_value=100
                )
                for name in names
            },
        )
        shared = table[table["kind"] == "ใช้ร่วมกัน"]["skill_name"].tolist()
        if shared:
            st.success("เรียนแล้วเปิดทางได้ทุกอาชีพที่เลือก: " + ", ".join(shared[:10]))
