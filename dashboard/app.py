"""CSJob dashboard: what the Thai tech job market asks for.

uv run streamlit run dashboard/app.py
"""

from dataclasses import dataclass

import streamlit as st

import common
import rules
from data import load


@dataclass
class Filters:
    groups: list[str]
    levels: list[str]
    quarter: str
    quarters: list[str]  # every quarter with data, oldest first


def sidebar_filters() -> Filters | None:
    role_quarter = load("mart_role_quarter")
    quarters = sorted(role_quarter["quarter"].unique())
    st.sidebar.header("ตัวกรอง")
    groups = st.sidebar.multiselect(
        "กลุ่มอาชีพ",
        list(rules.GROUP_LABELS),
        default=list(rules.GROUP_LABELS),
        format_func=rules.GROUP_LABELS.get,
        key="groups",
    )
    levels = st.sidebar.multiselect(
        "ระดับตำแหน่ง",
        rules.LEVELS,
        default=rules.DEFAULT_LEVELS,
        format_func=rules.LEVEL_LABELS.get,
        key="levels",
    )
    if not quarters:
        return None
    quarter = st.sidebar.selectbox(
        "ไตรมาส (ตามวันที่เห็นประกาศครั้งแรก)",
        quarters[::-1],
        key="quarter",
    )
    return Filters(groups=groups, levels=levels, quarter=quarter, quarters=quarters)


def main() -> None:
    st.set_page_config(page_title="ตลาดงานสาย tech ในไทย", page_icon="📊", layout="wide")
    common.apply_style()
    filters = sidebar_filters()

    from views import about, compare, my_skills, overview, role  # noqa: PLC0415 (after page config)

    def need_data(render):
        def page():
            if filters is None:
                st.info("ยังไม่มีข้อมูล รอ pipeline รอบแรก")
                return
            if not filters.groups or not filters.levels:
                st.info("เลือกกลุ่มอาชีพและระดับตำแหน่งอย่างน้อยอย่างละ 1 ค่า")
                return
            render(filters)

        return page

    nav = st.navigation(
        [
            st.Page(
                need_data(overview.render), title="ภาพรวมตลาด", url_path="overview", default=True
            ),
            st.Page(need_data(role.render), title="เจาะอาชีพ", url_path="role"),
            st.Page(need_data(compare.render), title="เทียบอาชีพ", url_path="compare"),
            st.Page(need_data(my_skills.render), title="ทักษะของฉัน", url_path="my-skills"),
            st.Page(about.render, title="เกี่ยวกับข้อมูล", url_path="about"),
        ]
    )
    nav.run()


main()
