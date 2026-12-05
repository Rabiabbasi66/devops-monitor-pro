"""Core Overview Dashboard with 3D Hero, Plotly 3D Topology, and live auto-refresh."""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from api.client import APIClient
from components.charts_3d import build_topology_3d
from components.hero_3d import render_3d_network_hero
from components.kpi_cards import render_kpi_grid
from components.styles import status_pill_html
from config import ACCENT_COLOR, API_URL, AUTO_REFRESH_SECONDS
from services.data_service import (
    fetch_alerts,
    fetch_backend_health,
    fetch_dashboard_summary,
    fetch_servers,
    invalidate_data_cache,
)


def _render_resource_chart(servers: list[dict]) -> go.Figure:
    """Build a crisp grouped bar chart comparing CPU, Memory, and Disk across nodes."""
    names = [s.get("name", "node") for s in servers]
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            name="CPU %",
            x=names,
            y=[float(s.get("cpu_usage") or 0) for s in servers],
            marker_color=ACCENT_COLOR,
        )
    )
    fig.add_trace(
        go.Bar(
            name="Memory %",
            x=names,
            y=[float(s.get("memory_usage") or 0) for s in servers],
            marker_color="#10B981",
        )
    )
    fig.add_trace(
        go.Bar(
            name="Disk %",
            x=names,
            y=[float(s.get("disk_usage") or 0) for s in servers],
            marker_color="#F59E0B",
        )
    )
    fig.update_layout(
        barmode="group",
        height=400,
        margin=dict(l=12, r=12, t=24, b=16),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#E2E8F0", size=11),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        yaxis=dict(range=[0, 105], gridcolor="rgba(148,163,184,0.12)", title="Usage (%)"),
        xaxis=dict(showgrid=False),
    )
    return fig


def _render_live_telemetry(api: APIClient) -> None:
    """Render live KPIs, 3D topology, fleet table, and active alerts."""
    token = st.session_state.get("token") or ""
    token_key = api.token_fingerprint()
    nonce = st.session_state.get("cache_nonce", 0)

    health = fetch_backend_health(API_URL)
    stats, status_code, err = fetch_dashboard_summary(API_URL, token, token_key, nonce)
    servers_list, srv_code, _ = fetch_servers(API_URL, token, token_key, nonce)
    pending_alerts, _, _ = fetch_alerts(API_URL, token, token_key, nonce, pending_only=True)

    # Top status bar
    head_left, head_right = st.columns([3, 1])
    with head_left:
        pill_tone = "green" if health.get("reachable") else "red"
        pill_text = (
            f"API Connected ({health.get('latency_ms', '-')}ms)"
            if health.get("reachable")
            else "API Unreachable"
        )
        st.markdown(status_pill_html(pill_text, pill_tone), unsafe_allow_html=True)
    with head_right:
        if st.session_state.get("auto_refresh"):
            st.caption(f"Auto-refreshing every {AUTO_REFRESH_SECONDS}s")

    # 3D hero - lazy loaded, shows static gradient until Three.js loads
    # Lite mode: show simple static banner for faster loading
    if st.session_state.get("lite_mode", False):
        # Simple static banner for lite mode
        st.markdown(f"""
        <div style="
            background: linear-gradient(135deg, rgba(56, 189, 248, 0.15), rgba(16, 185, 129, 0.08));
            border: 1px solid rgba(56, 189, 248, 0.22);
            border-radius: 16px;
            padding: 24px;
            margin: 16px 0;
            text-align: center;
        ">
            <h2 style="margin: 0; color: #F8FAFC; font-size: 1.5rem;">Infrastructure Command Center</h2>
            <p style="margin: 8px 0 0 0; color: #94A3B8; font-size: 0.9rem;">
                Monitoring {len(servers_list)} registered node(s) · {len(pending_alerts)} active alert(s)
            </p>
            <p style="margin: 12px 0 0 0; color: #64748B; font-size: 0.8rem;">
                Lite mode enabled - 3D visualization disabled for faster loading
            </p>
        </div>
        """, unsafe_allow_html=True)
    else:
        render_3d_network_hero(
            title="Infrastructure Command Center",
            subtitle=f"Monitoring {len(servers_list)} registered node(s) · {len(pending_alerts)} active alert(s)",
            servers=servers_list,
            height=180,
            lazy_load=True,
        )

    if status_code == 401 or srv_code == 401:
        st.warning("Your session has expired. Please sign in again.")
        api.clear_session()
        st.rerun()
        return

    if stats is None:
        st.error(f"Unable to load dashboard telemetry (status {status_code or 'network error'}).")
        if err:
            st.caption(err)
        return

    if stats.get("total_servers", 0) == 0:
        render_kpi_grid(
            [
                {"label": "Total Nodes", "value": "0", "subtext": "Awaiting enrollment", "tone": "slate"},
                {"label": "Fleet Uptime", "value": "—", "subtext": "No nodes reporting", "tone": "slate"},
                {"label": "Active Alerts", "value": "0", "subtext": "All clear", "tone": "green"},
            ]
        )
        st.info("No servers registered yet. Open **Servers & Metrics** to add a server and enroll an agent.")
        if st.button("Go to Servers & Metrics", type="primary"):
            st.session_state["pending_page"] = "Servers & Metrics"
            st.rerun()
        return

    critical_count = stats.get("critical_servers", 0)
    warning_count = stats.get("warning_servers", 0)
    online_count = stats.get("online_servers", 0)
    total_count = stats.get("total_servers", 0)
    uptime_pct = float(stats.get("uptime_percentage", 0))
    pending_count = stats.get("pending_alerts", len(pending_alerts))

    fleet_tone = "red" if critical_count > 0 else ("amber" if warning_count > 0 else "green")
    alert_tone = "red" if pending_count > 0 else "green"

    render_kpi_grid(
        [
            {
                "label": "Online Nodes",
                "value": f"{online_count}/{total_count}",
                "subtext": f"{stats.get('offline_servers', 0)} offline",
                "tone": fleet_tone,
            },
            {
                "label": "Fleet Uptime",
                "value": f"{uptime_pct:.1f}%",
                "subtext": f"{critical_count} critical · {warning_count} warning",
                "tone": fleet_tone,
            },
            {
                "label": "Avg CPU Load",
                "value": f"{float(stats.get('avg_cpu', 0)):.1f}%",
                "subtext": "Fleet mean utilization",
                "tone": "amber" if float(stats.get("avg_cpu", 0)) >= 80 else "green",
            },
            {
                "label": "Avg Memory",
                "value": f"{float(stats.get('avg_memory', 0)):.1f}%",
                "subtext": f"Avg Disk: {float(stats.get('avg_disk', 0)):.1f}%",
                "tone": "amber" if float(stats.get("avg_memory", 0)) >= 85 else "green",
            },
            {
                "label": "Active Alerts",
                "value": str(pending_count),
                "subtext": "Unresolved threshold events",
                "tone": alert_tone,
            },
        ]
    )

    col_3d, col_bar = st.columns([1.05, 1])
    with col_3d:
        st.markdown("#### 3D Infrastructure Topology")
        st.plotly_chart(build_topology_3d(servers_list), use_container_width=True)
    with col_bar:
        st.markdown("#### Fleet Resource Utilization")
        st.plotly_chart(_render_resource_chart(servers_list), use_container_width=True)

    st.markdown("#### Service & Node Health Matrix")
    rows = []
    for s in servers_list:
        uptime_hrs = float(s.get("uptime") or 0) / 3600.0
        rows.append(
            {
                "Node": s.get("name", "Unknown"),
                "Type": s.get("server_type", "—"),
                "Health": str(s.get("health_status", "unknown")).upper(),
                "CPU %": round(float(s.get("cpu_usage") or 0), 1),
                "Memory %": round(float(s.get("memory_usage") or 0), 1),
                "Disk %": round(float(s.get("disk_usage") or 0), 1),
                "Uptime (h)": round(uptime_hrs, 1),
                "Last Seen": (s.get("last_seen") or "Never")[:19].replace("T", " "),
            }
        )
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

    st.markdown("#### Active Alerts")
    if not pending_alerts:
        st.success("All monitored systems are operating within thresholds.")
    else:
        for alert in pending_alerts[:6]:
            alert_id = alert.get("id")
            sev = str(alert.get("severity", "unknown")).lower()
            tone = "red" if sev == "critical" else ("amber" if sev in ("high", "medium") else "green")
            server_name = alert.get("server_name", "Unknown")
            message = alert.get("message", "")

            with st.container(border=True):
                c_info, c_act1, c_act2 = st.columns([3.5, 1, 1])
                with c_info:
                    import html
                    safe_server_name = html.escape(str(server_name))
                    safe_message = html.escape(str(message))
                    st.markdown(
                        f"{status_pill_html(sev.upper(), tone)} &nbsp; **{safe_server_name}** — {safe_message}",
                        unsafe_allow_html=True,
                    )
                with c_act1:
                    if st.button("Resolve", key=f"dash_res_{alert_id}", use_container_width=True):
                        resp = api.put(f"/alerts/{alert_id}/resolve")
                        if resp.status_code == 200:
                            invalidate_data_cache()
                            st.rerun()
                        else:
                            st.error("Failed to resolve alert")
                with c_act2:
                    if st.button("Inspect", key=f"dash_srv_{alert_id}", use_container_width=True):
                        st.session_state["selected_server"] = alert.get("server_id")
                        st.session_state["pending_page"] = "Servers & Metrics"
                        st.rerun()


def render(api: APIClient) -> None:
    """Render the Dashboard page with optional Streamlit fragment auto-refresh."""
    interval = AUTO_REFRESH_SECONDS if st.session_state.get("auto_refresh") else None

    @st.fragment(run_every=interval)
    def _fragment_body() -> None:
        _render_live_telemetry(api)

    _fragment_body()
