"""Unified Servers & Metrics Deep-Dive page (replaces separate Servers + Server Detail pages)."""

import os
from datetime import datetime
from typing import Any, Dict, List

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

from api.client import APIClient
from components.charts_3d import build_resource_surface_3d
from components.kpi_cards import render_kpi_grid
from components.styles import status_pill_html
from config import ACCENT_COLOR, API_URL, DEFAULT_AGENT_DOWNLOAD_URL
from services.data_service import (
    fetch_server_metrics,
    fetch_servers,
    invalidate_data_cache,
)


def _health_tone(health: str) -> str:
    h = (health or "").lower()
    if h == "healthy":
        return "green"
    if h == "warning":
        return "amber"
    if h == "critical":
        return "red"
    return "slate"


def _render_install_agent_wizard(api: APIClient, server_id: str) -> None:
    """Client-facing agent enrollment wizard (one-time expiring code)."""
    st.markdown("##### Install Monitoring Agent")
    os_choice = st.selectbox(
        "Target Operating System",
        ["Windows", "Linux", "macOS"],
        key=f"os_{server_id}",
    )

    if st.button("Generate Enrollment Code", key=f"gen_{server_id}", type="primary"):
        resp = api.post(f"/agents/{server_id}/enrollment")
        if resp.status_code == 200:
            st.session_state[f"enrollment_{server_id}"] = resp.json()
            st.rerun()
        else:
            st.error("Failed to generate enrollment code.")

    enrollment_data = st.session_state.get(f"enrollment_{server_id}")
    if enrollment_data:
        token = enrollment_data["enrollment_token"]
        expires_at = enrollment_data.get("expires_at", "20 minutes")
        st.warning(f"One-time code expires at **{expires_at}**.")
        st.code(token, language="text")

        if os_choice == "Windows":
            download_url = os.getenv("AGENT_DOWNLOAD_URL", DEFAULT_AGENT_DOWNLOAD_URL)
            st.link_button("Download Windows Agent", download_url, use_container_width=True)
            st.code(f'DevOpsMonitorAgent.exe --enroll "{token}"', language="powershell")
        else:
            st.code(f'python3 agent.py --enroll "{token}"', language="bash")

        col_a, col_b = st.columns(2)
        with col_a:
            if st.button("Check Connection", key=f"chk_{server_id}", use_container_width=True):
                invalidate_data_cache()
                resp = api.get(f"/servers/{server_id}")
                if resp.status_code == 200 and resp.json().get("last_seen"):
                    st.success("Agent connected and reporting metrics.")
                    st.session_state.pop(f"enrollment_{server_id}", None)
                    st.rerun()
                else:
                    st.info("Agent has not checked in yet.")
        with col_b:
            if st.button("Discard Code", key=f"disc_{server_id}", use_container_width=True):
                st.session_state.pop(f"enrollment_{server_id}", None)
                st.rerun()


def _render_metrics_history_charts(df: pd.DataFrame) -> go.Figure:
    """Render CPU, Memory, Disk, and Network time-series charts."""
    fig = make_subplots(
        rows=2,
        cols=2,
        subplot_titles=("CPU Usage (%)", "Memory Usage (%)", "Disk Usage (%)", "Network I/O"),
    )
    fig.add_trace(
        go.Scatter(
            x=df["timestamp"],
            y=df["cpu_usage"],
            name="CPU",
            mode="lines",
            line=dict(color=ACCENT_COLOR, width=2),
            fill="tozeroy",
            fillcolor="rgba(56, 189, 248, 0.12)",
        ),
        row=1,
        col=1,
    )
    fig.add_trace(
        go.Scatter(
            x=df["timestamp"],
            y=df["memory_usage"],
            name="Memory",
            mode="lines",
            line=dict(color="#10B981", width=2),
            fill="tozeroy",
            fillcolor="rgba(16, 185, 129, 0.12)",
        ),
        row=1,
        col=2,
    )
    fig.add_trace(
        go.Scatter(
            x=df["timestamp"],
            y=df["disk_usage"],
            name="Disk",
            mode="lines",
            line=dict(color="#F59E0B", width=2),
            fill="tozeroy",
            fillcolor="rgba(245, 158, 11, 0.12)",
        ),
        row=2,
        col=1,
    )
    if "network_received" in df.columns and "network_sent" in df.columns:
        fig.add_trace(
            go.Scatter(
                x=df["timestamp"],
                y=df["network_received"],
                name="Net RX",
                mode="lines",
                line=dict(color="#818CF8", width=2),
            ),
            row=2,
            col=2,
        )
        fig.add_trace(
            go.Scatter(
                x=df["timestamp"],
                y=df["network_sent"],
                name="Net TX",
                mode="lines",
                line=dict(color="#EC4899", width=2),
            ),
            row=2,
            col=2,
        )

    fig.update_layout(
        height=540,
        margin=dict(l=12, r=12, t=36, b=16),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#E2E8F0", size=11),
        hovermode="x unified",
        showlegend=True,
    )
    fig.update_xaxes(showgrid=True, gridcolor="rgba(148,163,184,0.1)")
    fig.update_yaxes(showgrid=True, gridcolor="rgba(148,163,184,0.1)")
    return fig


def _render_server_deep_dive(api: APIClient, server: Dict[str, Any]) -> None:
    """Render detailed metrics, 3D surface, top processes, and thresholds for a server."""
    server_id = str(server.get("id"))
    health = str(server.get("health_status", "unknown"))
    uptime = float(server.get("uptime") or 0)
    uptime_str = (
        f"{uptime / 86400:.1f}d"
        if uptime > 86400
        else (f"{uptime / 3600:.1f}h" if uptime > 3600 else f"{uptime:.0f}s")
    )

    import html
    safe_server_name = html.escape(str(server.get('name', 'Node')))
    st.markdown(
        f"### {safe_server_name} &nbsp; {status_pill_html(health.upper(), _health_tone(health))}",
        unsafe_allow_html=True,
    )

    render_kpi_grid(
        [
            {
                "label": "CPU Usage",
                "value": f"{float(server.get('cpu_usage') or 0):.1f}%",
                "subtext": f"IP: {server.get('ip_address', 'N/A')}",
                "tone": _health_tone(health),
            },
            {
                "label": "Memory Usage",
                "value": f"{float(server.get('memory_usage') or 0):.1f}%",
                "subtext": f"OS: {server.get('operating_system') or 'N/A'}",
                "tone": _health_tone(health),
            },
            {
                "label": "Disk Usage",
                "value": f"{float(server.get('disk_usage') or 0):.1f}%",
                "subtext": f"Type: {server.get('server_type', 'N/A')}",
                "tone": _health_tone(health),
            },
            {
                "label": "Uptime",
                "value": uptime_str,
                "subtext": f"Agent: {server.get('agent_status', 'unknown')}",
                "tone": "green" if health == "healthy" else "slate",
            },
        ]
    )

    hours_map = {"1 Hour": 1, "6 Hours": 6, "24 Hours": 24, "72 Hours": 72}
    range_label = st.selectbox("Metrics Window", list(hours_map.keys()), index=2, key="srv_hours")
    hours = hours_map[range_label]

    token = st.session_state.get("token") or ""
    items, m_code, _ = fetch_server_metrics(
        API_URL, token, api.token_fingerprint(), server_id, hours, st.session_state.get("cache_nonce", 0)
    )

    tab_2d, tab_3d, tab_proc, tab_thresh = st.tabs(
        ["Time-Series Metrics", "3D Resource Surface", "Top Processes", "Thresholds & Agent"]
    )

    with tab_2d:
        if m_code == 200 and items:
            df = pd.DataFrame(items)
            df["timestamp"] = pd.to_datetime(df["timestamp"])
            df = df.sort_values("timestamp")
            st.plotly_chart(_render_metrics_history_charts(df), use_container_width=True)
        else:
            st.info("No metric samples collected in this window yet. Ensure the agent is connected.")

    with tab_3d:
        if m_code == 200 and items and len(items) >= 2:
            df = pd.DataFrame(items)
            df["timestamp"] = pd.to_datetime(df["timestamp"])
            df = df.sort_values("timestamp")
            st.plotly_chart(build_resource_surface_3d(df), use_container_width=True)
        else:
            st.info("At least 2 metric samples are needed to plot the 3D resource surface.")

    with tab_proc:
        if items:
            latest = items[0]
            processes = latest.get("processes") or {}
            col_c, col_m = st.columns(2)
            with col_c:
                st.markdown("**Top CPU Processes**")
                top_cpu = processes.get("top_cpu", [])
                if top_cpu:
                    st.dataframe(pd.DataFrame(top_cpu), use_container_width=True, hide_index=True)
                else:
                    st.caption("No CPU process snapshot reported.")
            with col_m:
                st.markdown("**Top Memory Processes**")
                top_mem = processes.get("top_memory", [])
                if top_mem:
                    st.dataframe(pd.DataFrame(top_mem), use_container_width=True, hide_index=True)
                else:
                    st.caption("No memory process snapshot reported.")
        else:
            st.info("No process snapshots available yet.")

    with tab_thresh:
        thresholds = server.get("thresholds") or {}
        with st.form(f"thresholds_{server_id}"):
            c1, c2, c3 = st.columns(3)
            with c1:
                cpu_w = st.number_input("CPU Warning (%)", 0.0, 100.0, float(thresholds.get("cpu_warning", 80.0)))
                cpu_c = st.number_input("CPU Critical (%)", 0.0, 100.0, float(thresholds.get("cpu_critical", 95.0)))
            with c2:
                mem_w = st.number_input("Memory Warning (%)", 0.0, 100.0, float(thresholds.get("memory_warning", 85.0)))
                mem_c = st.number_input("Memory Critical (%)", 0.0, 100.0, float(thresholds.get("memory_critical", 95.0)))
            with c3:
                disk_w = st.number_input("Disk Warning (%)", 0.0, 100.0, float(thresholds.get("disk_warning", 85.0)))
                disk_c = st.number_input("Disk Critical (%)", 0.0, 100.0, float(thresholds.get("disk_critical", 90.0)))

            if st.form_submit_button("Save Thresholds", type="primary", use_container_width=True):
                resp = api.put(
                    f"/servers/{server_id}/thresholds",
                    json={
                        "thresholds": {
                            "cpu_warning": cpu_w,
                            "cpu_critical": cpu_c,
                            "memory_warning": mem_w,
                            "memory_critical": mem_c,
                            "disk_warning": disk_w,
                            "disk_critical": disk_c,
                        }
                    },
                )
                if resp.status_code == 200:
                    invalidate_data_cache()
                    st.success("Alert thresholds saved.")
                    st.rerun()
                else:
                    st.error("Failed to save thresholds.")

        st.divider()
        _render_install_agent_wizard(api, server_id)


def render(api: APIClient) -> None:
    st.title("🖥️ Servers & Metrics")

    with st.expander("➕ Add Server", expanded=False):
        with st.form("add_server_form"):
            c1, c2 = st.columns(2)
            with c1:
                name = st.text_input("Server Name", placeholder="prod-api-01")
                ip_address = st.text_input("IP Address", value="127.0.0.1")
            with c2:
                server_type = st.selectbox("Server Type", ["web", "api", "db", "cache", "local", "other"])
                tags = st.text_input("Tags (comma-separated)", placeholder="production, linux")

            if st.form_submit_button("Register Server", type="primary", use_container_width=True):
                if not name.strip() or not ip_address.strip():
                    st.error("Server name and IP address are required.")
                else:
                    resp = api.post(
                        "/servers",
                        json={
                            "name": name.strip(),
                            "ip_address": ip_address.strip(),
                            "server_type": server_type,
                            "tags": [t.strip() for t in tags.split(",") if t.strip()],
                        },
                    )
                    if resp.status_code in (200, 201):
                        created = resp.json()
                        st.session_state["selected_server"] = created.get("id")
                        invalidate_data_cache()
                        st.success("Server registered. Generate an enrollment code below to connect the agent.")
                        st.rerun()
                    else:
                        st.error(f"Failed to register server (HTTP {resp.status_code}).")

    token = st.session_state.get("token") or ""
    servers, status_code, err = fetch_servers(
        API_URL, token, api.token_fingerprint(), st.session_state.get("cache_nonce", 0)
    )

    if status_code == 401:
        st.warning("Session expired. Please sign in again.")
        api.clear_session()
        st.rerun()
        return

    if status_code != 200 and not servers:
        st.error(f"Failed to load servers (HTTP {status_code or 'network error'}).")
        if err:
            st.caption(err)
        return

    if not servers:
        st.info("No servers registered yet. Add your first server above.")
        return

    f1, f2 = st.columns([2, 1])
    with f1:
        query = st.text_input("Filter by name, IP, or tag", placeholder="Search nodes...").strip().lower()
    with f2:
        health_filter = st.selectbox("Health Filter", ["All", "healthy", "warning", "critical", "offline"])

    filtered: List[Dict[str, Any]] = []
    for srv in servers:
        if query:
            haystack = f"{srv.get('name', '')} {srv.get('ip_address', '')} {srv.get('tags', [])}".lower()
            if query not in haystack:
                continue
        if health_filter != "All" and str(srv.get("health_status", "")).lower() != health_filter:
            continue
        filtered.append(srv)

    if not filtered:
        st.info("No servers match the active filters.")
        return

    # Server selection & delete bar
    id_to_server = {str(s["id"]): s for s in filtered if s.get("id")}
    server_ids = list(id_to_server.keys())
    default_idx = (
        server_ids.index(st.session_state["selected_server"])
        if st.session_state.get("selected_server") in id_to_server
        else 0
    )

    sel_col, del_col = st.columns([3, 1])
    with sel_col:
        selected_id = st.selectbox(
            "Select Node for Deep-Dive",
            server_ids,
            index=default_idx,
            format_func=lambda sid: (
                f"{id_to_server[sid].get('name', 'Node')} "
                f"({id_to_server[sid].get('ip_address', 'N/A')}) — "
                f"{str(id_to_server[sid].get('health_status', 'unknown')).upper()}"
            ),
        )
        st.session_state["selected_server"] = selected_id
    with del_col:
        st.markdown("<div style='height:28px;'></div>", unsafe_allow_html=True)
        if st.button("🗑️ Delete Node", use_container_width=True):
            del_resp = api.delete(f"/servers/{selected_id}")
            if del_resp.status_code in (200, 204):
                st.session_state["selected_server"] = None
                invalidate_data_cache()
                st.success("Server deleted.")
                st.rerun()
            else:
                st.error("Failed to delete server.")

    st.divider()
    _render_server_deep_dive(api, id_to_server[selected_id])
