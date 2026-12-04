"""CI/CD & Deployment Pipeline Status page."""

import pandas as pd
import plotly.express as px
import streamlit as st

from api.client import APIClient
from components.kpi_cards import render_kpi_grid
from components.styles import status_pill_html
from config import ACCENT_COLOR, API_URL, GITHUB_REPO
from services.data_service import fetch_backend_health, fetch_cicd_pipelines


def render(api: APIClient) -> None:
    st.title("🚀 CI/CD & Deployments")

    health = fetch_backend_health(API_URL)
    pipeline_data = fetch_cicd_pipelines(GITHUB_REPO)
    runs = pipeline_data["runs"]
    source = pipeline_data["source"]

    # Production environment status cards
    api_tone = "green" if health.get("reachable") else "red"
    db_tone = "green" if health.get("database") == "connected" else "red"
    mon_tone = "green" if health.get("monitoring_service") == "running" else "amber"

    success_runs = sum(1 for r in runs if r.get("conclusion") == "success")
    failed_runs = sum(1 for r in runs if r.get("conclusion") in ("failure", "timed_out"))
    avg_dur = round(sum(r.get("duration_s", 0) for r in runs) / max(len(runs), 1))

    render_kpi_grid(
        [
            {
                "label": "Backend API (Vercel)",
                "value": str(health.get("status", "unknown")).upper(),
                "subtext": f"Latency: {health.get('latency_ms', 'N/A')} ms",
                "tone": api_tone,
            },
            {
                "label": "MongoDB Cluster",
                "value": str(health.get("database", "unknown")).upper(),
                "subtext": "Beanie ODM persistence",
                "tone": db_tone,
            },
            {
                "label": "Monitor Worker",
                "value": str(health.get("monitoring_service", "unknown")).upper(),
                "subtext": "Offline & alert loop",
                "tone": mon_tone,
            },
            {
                "label": "CI Pass Rate",
                "value": f"{int((success_runs / max(len(runs), 1)) * 100)}%",
                "subtext": f"{success_runs} passed · {failed_runs} failed · ~{avg_dur}s avg",
                "tone": "red" if failed_runs > 0 else "green",
            },
        ]
    )

    if source == "live_github":
        st.markdown(
            status_pill_html(f"Live GitHub Actions ({GITHUB_REPO})", "green"),
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            status_pill_html("Pipeline Baseline (GitHub API rate-limited/offline)", "amber"),
            unsafe_allow_html=True,
        )

    st.divider()

    df = pd.DataFrame(runs)
    col_tbl, col_chart = st.columns([1.35, 1])

    with col_tbl:
        st.markdown("#### Recent Workflow Runs & Releases")
        display_df = df[["pipeline", "branch", "commit", "conclusion", "duration_s", "timestamp"]].copy()
        display_df.columns = ["Pipeline", "Branch", "Commit", "Status", "Duration (s)", "Timestamp"]
        st.dataframe(display_df, use_container_width=True, hide_index=True)

    with col_chart:
        st.markdown("#### Build Duration Trend")
        fig = px.bar(
            df.head(8),
            x="duration_s",
            y="pipeline",
            orientation="h",
            color="conclusion",
            color_discrete_map={
                "success": "#10B981",
                "failure": "#EF4444",
                "cancelled": "#64748B",
                "in_progress": ACCENT_COLOR,
            },
            labels={"duration_s": "Duration (s)", "pipeline": ""},
        )
        fig.update_layout(
            height=340,
            margin=dict(l=8, r=8, t=12, b=12),
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font=dict(color="#E2E8F0", size=11),
            showlegend=True,
        )
        fig.update_xaxes(gridcolor="rgba(148,163,184,0.12)")
        st.plotly_chart(fig, use_container_width=True)
