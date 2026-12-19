"""Pieces every page shows: the look (dark glass cards), the data bar and low-data warnings."""

import pandas as pd
import streamlit as st

import rules
from data import load

# Dark glass look: a soft glow behind the page and see-through cards on top.
# Colours and fonts are in .streamlit/config.toml; this only adds what the theme can't.
STYLE = """
<style>
.stApp {
  background:
    radial-gradient(1100px 600px at 12% -10%, rgba(244, 184, 96, 0.22), transparent 60%),
    radial-gradient(900px 600px at 100% 0%, rgba(111, 211, 193, 0.14), transparent 55%),
    radial-gradient(900px 700px at 50% 110%, rgba(169, 156, 245, 0.12), transparent 60%),
    #0e1014;
  background-attachment: fixed;
}
[data-testid="stHeader"] { background: transparent; }
[data-testid="stSidebar"] {
  background: rgba(18, 21, 27, 0.72);
  backdrop-filter: blur(18px);
  border-right: 1px solid rgba(255, 255, 255, 0.06);
}
/* every card() and every st.columns(..., border=True) = one glass card */
[class*="st-key-card_"],
[data-testid="stColumn"].stPrintBorderedColumn {
  background: linear-gradient(160deg, rgba(255, 255, 255, 0.10), rgba(255, 255, 255, 0.035));
  border: 1px solid rgba(255, 255, 255, 0.12) !important;
  border-radius: 20px !important;
  backdrop-filter: blur(16px);
  box-shadow: 0 10px 30px rgba(0, 0, 0, 0.28), inset 0 1px 0 rgba(255, 255, 255, 0.05);
  padding: 1.1rem 1.25rem !important;
}
/* buttons and other clickable bits grow a little under the mouse */
[data-testid="stSidebarNavLink"],
[data-testid="stButton"] button,
[data-testid="stDownloadButton"] button,
[data-testid="stLinkButton"] a,
[data-testid="stFormSubmitButton"] button,
[data-testid="stExpander"] summary,
[data-testid="stSidebarCollapseButton"] button,
[data-tag] {
  transition: transform 0.15s ease, box-shadow 0.15s ease, background-color 0.15s ease;
}
[data-testid="stSidebarNavLink"]:hover,
[data-testid="stButton"] button:hover,
[data-testid="stDownloadButton"] button:hover,
[data-testid="stLinkButton"] a:hover,
[data-testid="stFormSubmitButton"] button:hover,
[data-testid="stSidebarCollapseButton"] button:hover,
[data-tag]:hover {
  transform: scale(1.05);
  box-shadow: 0 6px 18px rgba(0, 0, 0, 0.35);
}
[data-testid="stExpander"] summary:hover { transform: scale(1.01); }
@media (prefers-reduced-motion: reduce) {
  [data-testid="stSidebarNavLink"]:hover, [data-testid="stButton"] button:hover,
  [data-testid="stDownloadButton"] button:hover, [data-testid="stLinkButton"] a:hover,
  [data-testid="stFormSubmitButton"] button:hover, [data-testid="stExpander"] summary:hover,
  [data-testid="stSidebarCollapseButton"] button:hover, [data-tag]:hover { transform: none; }
}
/* white text on the amber accent is hard to read: use dark text on amber */
[data-tag], [data-tag] *,
[data-testid^="stBaseButton-primary"], [data-testid^="stBaseButton-primary"] * {
  color: #1b1408 !important;
  fill: #1b1408;
}
[data-testid="stMetricLabel"] p { opacity: 0.7; font-size: 0.9rem; }
[data-testid="stMetricValue"] { letter-spacing: -0.02em; }
h1 { font-weight: 700 !important; letter-spacing: -0.01em; }
h2, h3 { font-weight: 600 !important; }
[class*="st-key-card_"] h3, .stPrintBorderedColumn h3 {
  font-size: 1.2rem !important;
  padding-top: 0.2rem;
}
/* charts and tables paint the dark page colour; "lighten" lets the card show through */
[data-testid="stVegaLiteChart"] canvas,
[data-testid="stVegaLiteChart"] svg,
[data-testid="stDataFrame"] canvas { mix-blend-mode: lighten; }
[data-testid="stCaptionContainer"] { opacity: 0.75; }
[data-testid="stDataFrame"], [data-testid="stAlert"] > div { border-radius: 14px; }
</style>
"""


def apply_style() -> None:
    st.html(STYLE)


def card(name: str):
    """A bordered box for one piece of data; the key gives the CSS a stable hook."""
    return st.container(border=True, key=f"card_{name}")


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
