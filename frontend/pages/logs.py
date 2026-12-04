"""Centralized Operational & Service Logs viewer with filtering and live refresh."""

import pandas as pd
import streamlit as st

from api.client import APIClient
from components.kpi_cards import render_kpi_grid
from components.styles import status_pill_html
from config import API_URL, AUTO_REFRESH_SECONDS
from services.data_service import (
    build_operational_logs,
    fetch_alerts,
    fetch_audit_logs,
    fetch_backend_health,
    fetch_servers,
)


def _render_logs_body(api: APIClient) -> None:
    token = st.session_state.get("token") or ""
    token_key = api.token_fingerprint()
    nonce = st.session_state.get("cache_nonce", 0)

    health = fetch_backend_health(API_URL)
    servers, _, _ = fetch_servers(API_URL, token, token_key, nonce)
    alerts, _, _ = fetch_alerts(API_URL, token, token_key, nonce)
    audit_logs, _ = fetch_audit_logs(API_URL, token, token_key, nonce)

    entries = build_operational_logs(servers, alerts, audit_logs, health)

    crit_count = sum(1 for e in entries if e["level"] == "CRITICAL")
    err_count = sum(1 for e in entries if e["level"] == "ERROR")
    warn_count = sum(1 for e in entries if e["level"] == "WARN")

    render_kpi_grid(
        [
            {"label": "Total Events", "value": str(len(entries)), "subtext": "Aggregated stream", "tone": "green"},
            {"label": "Critical", "value": str(crit_count), "subtext": "Immediate action", "tone": "red" if crit_count else "green"},
            {"label": "Errors", "value": str(err_count), "subtext": "Service / high alerts", "tone": "amber" if err_count else "green"},
            {"label": "Warnings", "value": str(warn_count), "subtext": "Threshold / audit", "tone": "amber" if warn_count else "slate"},
        ]
    )

    f1, f2, f3 = st.columns([1.2, 1.2, 2])
    with f1:
        level_filter = st.multiselect(
            "Severity Level",
            ["CRITICAL", "ERROR", "WARN", "INFO"],
            default=["CRITICAL", "ERROR", "WARN", "INFO"],
        )
    with f2:
        services = sorted({e["service"] for e in entries})
        svc_filter = st.multiselect("Service", services, default=services)
    with f3:
        search = st.text_input("Search Logs", placeholder="Filter by host, action, or message...").strip().lower()

    filtered = [
        e
        for e in entries
        if e["level"] in level_filter
        and e["service"] in svc_filter
        and (
            not search
            or search in e["message"].lower()
            or search in e["host"].lower()
            or search in e["service"].lower()
        )
    ]

    st.markdown(
        status_pill_html(f"Showing {len(filtered)} log line(s)", "green" if filtered else "slate"),
        unsafe_allow_html=True,
    )

    if not filtered:
        st.info("No log events match your active filters.")
        return

    df = pd.DataFrame(filtered)
    st.dataframe(df, use_container_width=True, hide_index=True, height=360)

    log_text = "\n".join(
        f"{row['timestamp']} | {row['level']:<8} | {row['service']:<15} | {row['host']} | {row['message']}"
        for row in filtered[:120]
    )
    st.code(log_text, language="log")

    st.download_button(
        "Download Filtered Logs (CSV)",
        data=df.to_csv(index=False).encode("utf-8"),
        file_name="devops_monitor_logs.csv",
        mime="text/csv",
    )


def render(api: APIClient) -> None:
    st.title("📜 Service Logs & Events")
    interval = AUTO_REFRESH_SECONDS if st.session_state.get("auto_refresh") else None

    @st.fragment(run_every=interval)
    def _logs_fragment() -> None:
        _render_logs_body(api)

    _logs_fragment()
