"""Core Alerts Management page with live pulse indicators and cache invalidation."""

import streamlit as st

from api.client import APIClient
from components.kpi_cards import render_kpi_grid
from components.styles import status_pill_html
from config import API_URL
from services.data_service import fetch_alerts, invalidate_data_cache


def render(api: APIClient) -> None:
    st.title("🚨 Alerts Management")

    c1, c2, c3 = st.columns([1.4, 1.4, 1])
    with c1:
        severity_filter = st.selectbox(
            "Severity",
            ["All", "Critical", "High", "Medium", "Low"],
            key="alert_sev_filter",
        )
    with c2:
        status_filter = st.selectbox(
            "Status",
            ["All", "Pending", "Acknowledged", "Resolved"],
            key="alert_status_filter",
        )
    with c3:
        unresolved_only = st.checkbox("Unresolved only", value=False, key="alert_unresolved")

    token = st.session_state.get("token") or ""
    alerts, status_code, err = fetch_alerts(
        API_URL, token, api.token_fingerprint(), st.session_state.get("cache_nonce", 0)
    )

    if status_code == 401:
        st.warning("Session expired. Please sign in again.")
        api.clear_session()
        st.rerun()
        return

    if status_code != 200 and not alerts:
        st.error(f"Failed to load alerts (HTTP {status_code or 'network error'}).")
        if err:
            st.caption(err)
        return

    total_alerts = len(alerts)
    critical_count = sum(1 for a in alerts if str(a.get("severity", "")).lower() == "critical")
    pending_count = sum(1 for a in alerts if str(a.get("status", "")).lower() == "pending")
    resolved_count = sum(1 for a in alerts if str(a.get("status", "")).lower() == "resolved")

    render_kpi_grid(
        [
            {"label": "Total Alerts", "value": str(total_alerts), "subtext": "Historical + active", "tone": "slate"},
            {"label": "Critical", "value": str(critical_count), "subtext": "High-severity triggers", "tone": "red" if critical_count else "green"},
            {"label": "Pending", "value": str(pending_count), "subtext": "Awaiting action", "tone": "amber" if pending_count else "green"},
            {"label": "Resolved", "value": str(resolved_count), "subtext": "Closed events", "tone": "green"},
        ]
    )

    filtered = alerts
    if severity_filter != "All":
        filtered = [a for a in filtered if str(a.get("severity", "")).lower() == severity_filter.lower()]
    if status_filter != "All":
        filtered = [a for a in filtered if str(a.get("status", "")).lower() == status_filter.lower()]
    if unresolved_only:
        filtered = [a for a in filtered if str(a.get("status", "")).lower() != "resolved"]

    if not filtered:
        st.success("No alerts match your current filters.")
        return

    st.markdown(f"#### Alert Feed ({len(filtered)})")
    for alert in filtered:
        alert_id = alert.get("id", "unknown")
        sev = str(alert.get("severity", "unknown")).lower()
        status = str(alert.get("status", "unknown")).lower()
        server_name = alert.get("server_name", "Unknown Server")
        message = alert.get("message", "No message")
        metric_type = alert.get("metric_type", "metric")
        val = float(alert.get("current_value") or 0)
        threshold = float(alert.get("threshold") or 0)
        created_at = str(alert.get("created_at", "Unknown"))[:19].replace("T", " ")

        tone = "red" if sev == "critical" else ("amber" if sev in ("high", "medium") else "green")
        status_tone = "green" if status == "resolved" else ("amber" if status == "pending" else "slate")

        with st.expander(f"[{sev.upper()}] {server_name} — {message}", expanded=(sev == "critical" and status != "resolved")):
            st.markdown(
                f"{status_pill_html(sev.upper(), tone)} &nbsp; {status_pill_html(status.upper(), status_tone)}",
                unsafe_allow_html=True,
            )
            st.write(
                f"**Metric:** `{metric_type}` | **Value:** `{val:.2f}` / **Threshold:** `{threshold:.2f}` | **Time:** `{created_at}`"
            )

            b1, b2, b3, b4 = st.columns(4)
            with b1:
                if status == "pending" and st.button("Acknowledge", key=f"ack_{alert_id}", use_container_width=True):
                    if api.put(f"/alerts/{alert_id}/acknowledge").status_code == 200:
                        invalidate_data_cache()
                        st.rerun()
                    else:
                        st.error("Failed to acknowledge alert.")
            with b2:
                if status != "resolved" and st.button("Resolve", key=f"res_{alert_id}", use_container_width=True):
                    if api.put(f"/alerts/{alert_id}/resolve").status_code == 200:
                        invalidate_data_cache()
                        st.rerun()
                    else:
                        st.error("Failed to resolve alert.")
            with b3:
                if status == "resolved" and st.button("Reopen", key=f"reopen_{alert_id}", use_container_width=True):
                    if api.put(f"/alerts/{alert_id}/reopen").status_code == 200:
                        invalidate_data_cache()
                        st.rerun()
                    else:
                        st.error("Failed to reopen alert.")
            with b4:
                if st.button("Inspect Server", key=f"srv_{alert_id}", use_container_width=True):
                    st.session_state["selected_server"] = alert.get("server_id")
                    st.session_state["pending_page"] = "Servers & Metrics"
                    st.rerun()
