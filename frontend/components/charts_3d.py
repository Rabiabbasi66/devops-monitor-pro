"""Plotly 3D visualizations for infrastructure topology and multi-metric surfaces."""

import math
from typing import Any, Dict, List

import pandas as pd
import plotly.graph_objects as go

from config import ACCENT_COLOR

HEALTH_COLOR_MAP = {
    "healthy": "#10B981",
    "warning": "#F59E0B",
    "critical": "#EF4444",
    "offline": "#64748B",
    "unknown": ACCENT_COLOR,
}


def build_topology_3d(servers: List[Dict[str, Any]]) -> go.Figure:
    """Create a 3D infrastructure topology graph (Scatter3d).

    - Origin (0, 0, 0) represents the Control Plane / API Gateway hub.
    - Each server sits on an orbital ring positioned by index and elevated along Z
      according to composite resource pressure (CPU/Memory/Disk average).
    """
    fig = go.Figure()

    # Control Plane Hub
    fig.add_trace(
        go.Scatter3d(
            x=[0],
            y=[0],
            z=[50],
            mode="markers+text",
            text=["API Control Plane"],
            textposition="top center",
            marker=dict(size=14, color=ACCENT_COLOR, symbol="diamond", opacity=0.95),
            hovertemplate="<b>API Control Plane</b><br>Gateway & Alert Engine<extra></extra>",
            name="Control Plane",
        )
    )

    if servers:
        xs, ys, zs, colors, sizes, labels, hovers = [], [], [], [], [], [], []
        edge_x, edge_y, edge_z = [], [], []
        count = len(servers)

        for idx, srv in enumerate(servers):
            angle = (2 * math.pi * idx) / max(count, 1)
            radius = 2.4 + (idx % 2) * 0.7
            x = radius * math.cos(angle)
            y = radius * math.sin(angle)
            cpu = float(srv.get("cpu_usage") or 0)
            mem = float(srv.get("memory_usage") or 0)
            disk = float(srv.get("disk_usage") or 0)
            load_z = round(0.45 * cpu + 0.35 * mem + 0.20 * disk, 1)

            health = str(srv.get("health_status", "unknown")).lower()
            name = str(srv.get("name", f"node-{idx+1}"))
            ip = str(srv.get("ip_address", "N/A"))
            srv_type = str(srv.get("server_type", "server"))

            xs.append(x)
            ys.append(y)
            zs.append(load_z)
            colors.append(HEALTH_COLOR_MAP.get(health, ACCENT_COLOR))
            sizes.append(max(9, min(20, 9 + load_z / 10)))
            labels.append(name)
            hovers.append(
                f"<b>{name}</b> ({srv_type})<br>"
                f"IP: {ip}<br>"
                f"Health: {health.upper()}<br>"
                f"CPU: {cpu:.1f}% | Mem: {mem:.1f}% | Disk: {disk:.1f}%<br>"
                f"Composite Load: {load_z:.1f}%"
            )

            edge_x.extend([0, x, None])
            edge_y.extend([0, y, None])
            edge_z.extend([50, load_z, None])

        fig.add_trace(
            go.Scatter3d(
                x=edge_x,
                y=edge_y,
                z=edge_z,
                mode="lines",
                line=dict(color="rgba(56, 189, 248, 0.35)", width=2),
                hoverinfo="skip",
                name="Mesh Links",
            )
        )

        fig.add_trace(
            go.Scatter3d(
                x=xs,
                y=ys,
                z=zs,
                mode="markers+text",
                text=labels,
                textposition="top center",
                marker=dict(
                    size=sizes,
                    color=colors,
                    opacity=0.92,
                    line=dict(color="#0F172A", width=1.5),
                ),
                hovertext=hovers,
                hoverinfo="text",
                name="Servers",
            )
        )

    fig.update_layout(
        height=400,
        margin=dict(l=0, r=0, t=10, b=0),
        showlegend=False,
        paper_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#E2E8F0", size=11),
        scene=dict(
            bgcolor="rgba(7, 11, 20, 0.35)",
            xaxis=dict(title="Mesh X", showgrid=True, gridcolor="rgba(148,163,184,0.12)", zeroline=False),
            yaxis=dict(title="Mesh Y", showgrid=True, gridcolor="rgba(148,163,184,0.12)", zeroline=False),
            zaxis=dict(title="Load (%)", range=[0, 100], showgrid=True, gridcolor="rgba(148,163,184,0.15)"),
            camera=dict(eye=dict(x=1.45, y=1.45, z=1.1)),
        ),
    )
    return fig


def build_resource_surface_3d(df: pd.DataFrame) -> go.Figure:
    """Build a 3D surface plot across time samples and resource dimensions (CPU/Mem/Disk)."""
    sample = df.tail(40).copy()
    z_matrix = [
        sample["cpu_usage"].fillna(0).astype(float).tolist(),
        sample["memory_usage"].fillna(0).astype(float).tolist(),
        sample["disk_usage"].fillna(0).astype(float).tolist(),
    ]
    time_labels = sample["timestamp"].dt.strftime("%H:%M").tolist()

    fig = go.Figure(
        data=[
            go.Surface(
                z=z_matrix,
                x=list(range(len(time_labels))),
                y=[0, 1, 2],
                colorscale=[
                    [0.0, "#0F172A"],
                    [0.4, "#0284C7"],
                    [0.7, "#38BDF8"],
                    [0.88, "#F59E0B"],
                    [1.0, "#EF4444"],
                ],
                cmin=0,
                cmax=100,
                showscale=True,
                colorbar=dict(title="Util %", thickness=12, len=0.7),
            )
        ]
    )
    fig.update_layout(
        height=380,
        margin=dict(l=0, r=0, t=10, b=0),
        paper_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#E2E8F0", size=11),
        scene=dict(
            bgcolor="rgba(7, 11, 20, 0.35)",
            xaxis=dict(
                title="Sample",
                tickvals=list(range(0, len(time_labels), max(1, len(time_labels) // 5))),
                ticktext=[
                    time_labels[i]
                    for i in range(0, len(time_labels), max(1, len(time_labels) // 5))
                ],
                gridcolor="rgba(148,163,184,0.12)",
            ),
            yaxis=dict(
                title="Metric",
                tickvals=[0, 1, 2],
                ticktext=["CPU", "Memory", "Disk"],
                gridcolor="rgba(148,163,184,0.12)",
            ),
            zaxis=dict(title="Usage (%)", range=[0, 100], gridcolor="rgba(148,163,184,0.15)"),
            camera=dict(eye=dict(x=1.6, y=-1.5, z=0.95)),
        ),
    )
    return fig
