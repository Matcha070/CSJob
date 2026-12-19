"""Bar charts with a hover highlight: the bar under the mouse lights up.

st.bar_chart can't do per-bar hover, so these build the same charts in Altair (which
Streamlit itself uses for st.bar_chart) and add a pointer selection."""

import altair as alt
import pandas as pd
import streamlit as st

BAR = "#f4b860"  # theme primaryColor (.streamlit/config.toml)
HIGHLIGHT = "#ffe3b3"


def bar_chart(data: pd.DataFrame, category: str, value: str, **kwargs) -> None:
    """Draw build_bar_chart(...) in the page."""
    st.altair_chart(build_bar_chart(data, category, value, **kwargs), width="stretch")


def build_bar_chart(
    data: pd.DataFrame,
    category: str,
    value: str,
    *,
    category_name: str,
    value_title: str,
    category_title: str = "",
    horizontal: bool = False,
    color: str | None = None,
) -> alt.Chart:
    """One bar per `category` (sorted by `value` when horizontal), or stacked by `color`.
    `category_name` names the category in the tooltip; `category_title` is the axis title."""
    hover = alt.selection_point(on="pointerover", clear="pointerout", fields=[color or category])
    cat_enc = alt.Y if horizontal else alt.X
    val_enc = alt.X if horizontal else alt.Y
    sort = "-x" if horizontal else None
    encodings = {
        "category": cat_enc(f"{category}:N", title=category_title, sort=sort),
        "value": val_enc(f"{value}:Q", title=value_title),
        "tooltip": [
            alt.Tooltip(f"{category}:N", title=category_name),
            *([alt.Tooltip(f"{color}:N")] if color else []),
            alt.Tooltip(f"{value}:Q", title=value_title, format=",.0f"),
        ],
    }
    # while the mouse is on a bar, the others fade so the hovered one stands out
    opacity = alt.condition(hover, alt.value(1.0), alt.value(0.4))
    if color:
        paint = alt.Color(f"{color}:N", title=color)
        stroke = alt.condition(hover, alt.value(HIGHLIGHT), alt.value(None), empty=False)
    else:
        paint = alt.condition(hover, alt.value(HIGHLIGHT), alt.value(BAR), empty=False)
        stroke = alt.value(None)
    return (
        alt.Chart(data)
        .mark_bar(cornerRadius=4, strokeWidth=2)
        .encode(
            encodings["category"],
            encodings["value"],
            color=paint,
            opacity=opacity,
            stroke=stroke,
            tooltip=encodings["tooltip"],
        )
        .add_params(hover)
    )
