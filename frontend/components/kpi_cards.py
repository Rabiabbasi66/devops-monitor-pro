"""Reusable glassmorphic KPI grid cards with live status pulses."""

import html
from typing import Dict, List

import streamlit as st


def render_kpi_grid(cards: List[Dict[str, str]]) -> None:
    """Render a responsive CSS grid of glassmorphism KPI cards.

    Each card dict supports: label, value, subtext (optional), tone (green|amber|red|slate).
    """
    items_html: List[str] = []
    for card in cards:
        label = html.escape(str(card.get("label", "")))
        value = html.escape(str(card.get("value", "—")))
        subtext = html.escape(str(card.get("subtext", "")))
        tone = card.get("tone", "slate")
        if tone not in ("green", "amber", "red", "slate"):
            tone = "slate"

        items_html.append(
            f'<div class="dmp-kpi-card">'
            f'  <div class="dmp-kpi-label">'
            f"    <span>{label}</span>"
            f'    <span class="dmp-dot dmp-dot-{tone}"></span>'
            f"  </div>"
            f'  <div class="dmp-kpi-value">{value}</div>'
            f'  <div class="dmp-kpi-sub">{subtext}</div>'
            f"</div>"
        )

    st.markdown(f'<div class="dmp-kpi-grid">{"".join(items_html)}</div>', unsafe_allow_html=True)
