"""Modern 2025/26 dark glassmorphism CSS and live status indicator components."""

import html
import streamlit as st

from config import ACCENT_COLOR


def inject_global_styles() -> None:
    """Inject modern dark glassmorphism theme, animations, pulse dots, and mobile grid CSS."""
    st.markdown(
        f"""
        <style>
        :root {{
            --dmp-bg: #070B14;
            --dmp-surface: rgba(15, 23, 42, 0.72);
            --dmp-surface-hover: rgba(22, 33, 58, 0.86);
            --dmp-border: rgba(148, 163, 184, 0.14);
            --dmp-border-accent: rgba(56, 189, 248, 0.35);
            --dmp-accent: {ACCENT_COLOR};
            --dmp-text: #F1F5F9;
            --dmp-muted: #94A3B8;
            --dmp-green: #10B981;
            --dmp-amber: #F59E0B;
            --dmp-red: #EF4444;
            --dmp-radius: 14px;
            --dmp-space-xs: 4px;
            --dmp-space-sm: 8px;
            --dmp-space-md: 16px;
            --dmp-space-lg: 24px;
        }}

        @keyframes dmpFadeIn {{
            from {{ opacity: 0; transform: translateY(6px); }}
            to {{ opacity: 1; transform: translateY(0); }}
        }}

        @keyframes dmpPulseGreen {{
            0% {{ box-shadow: 0 0 0 0 rgba(16, 185, 129, 0.7); }}
            70% {{ box-shadow: 0 0 0 8px rgba(16, 185, 129, 0); }}
            100% {{ box-shadow: 0 0 0 0 rgba(16, 185, 129, 0); }}
        }}

        @keyframes dmpPulseAmber {{
            0% {{ box-shadow: 0 0 0 0 rgba(245, 158, 11, 0.7); }}
            70% {{ box-shadow: 0 0 0 8px rgba(245, 158, 11, 0); }}
            100% {{ box-shadow: 0 0 0 0 rgba(245, 158, 11, 0); }}
        }}

        @keyframes dmpPulseRed {{
            0% {{ box-shadow: 0 0 0 0 rgba(239, 68, 68, 0.75); }}
            70% {{ box-shadow: 0 0 0 9px rgba(239, 68, 68, 0); }}
            100% {{ box-shadow: 0 0 0 0 rgba(239, 68, 68, 0); }}
        }}

        /* App canvas with soft ambient gradient */
        .stApp {{
            background:
                radial-gradient(circle at 12% 10%, rgba(56, 189, 248, 0.10), transparent 36%),
                radial-gradient(circle at 88% 18%, rgba(56, 189, 248, 0.06), transparent 32%),
                linear-gradient(180deg, #070B14 0%, #0A101F 100%);
            color: var(--dmp-text);
        }}

        /* Sidebar glass surface */
        section[data-testid="stSidebar"] {{
            background: linear-gradient(180deg, rgba(10, 16, 31, 0.96) 0%, rgba(7, 11, 20, 0.98) 100%);
            border-right: 1px solid var(--dmp-border);
        }}

        .block-container {{
            padding-top: 1.5rem;
            padding-bottom: 2.5rem;
            animation: dmpFadeIn 0.35s ease-out;
        }}

        h1, h2, h3, h4 {{
            color: var(--dmp-text) !important;
            letter-spacing: -0.02em;
        }}

        /* Glassmorphism cards */
        .dmp-card {{
            background: var(--dmp-surface);
            backdrop-filter: blur(14px);
            -webkit-backdrop-filter: blur(14px);
            border: 1px solid var(--dmp-border);
            border-radius: var(--dmp-radius);
            padding: var(--dmp-space-md);
            box-shadow: 0 8px 30px rgba(0, 0, 0, 0.35);
            transition: transform 0.2s ease, border-color 0.2s ease, background 0.2s ease;
            animation: dmpFadeIn 0.35s ease-out;
        }}
        .dmp-card:hover {{
            transform: translateY(-2px);
            border-color: var(--dmp-border-accent);
            background: var(--dmp-surface-hover);
        }}

        /* Responsive KPI grid (desktop 4-5 cols -> tablet 2-3 cols -> mobile 1-2 cols) */
        .dmp-kpi-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(175px, 1fr));
            gap: 14px;
            margin: 12px 0 20px 0;
        }}

        .dmp-kpi-card {{
            background: linear-gradient(145deg, rgba(15, 23, 42, 0.82), rgba(15, 23, 42, 0.56));
            backdrop-filter: blur(14px);
            -webkit-backdrop-filter: blur(14px);
            border: 1px solid var(--dmp-border);
            border-radius: var(--dmp-radius);
            padding: 16px 18px;
            box-shadow: 0 8px 24px rgba(2, 6, 23, 0.45);
            transition: transform 0.22s ease, border-color 0.22s ease, box-shadow 0.22s ease;
            position: relative;
            overflow: hidden;
        }}
        .dmp-kpi-card::before {{
            content: "";
            position: absolute;
            top: 0;
            left: 0;
            right: 0;
            height: 2px;
            background: linear-gradient(90deg, transparent, var(--dmp-accent), transparent);
            opacity: 0.55;
        }}
        .dmp-kpi-card:hover {{
            transform: translateY(-3px);
            border-color: var(--dmp-border-accent);
            box-shadow: 0 12px 32px rgba(56, 189, 248, 0.12);
        }}

        .dmp-kpi-label {{
            font-size: 0.78rem;
            text-transform: uppercase;
            letter-spacing: 0.06em;
            color: var(--dmp-muted);
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 8px;
        }}

        .dmp-kpi-value {{
            font-size: 1.75rem;
            font-weight: 700;
            color: var(--dmp-text);
            margin-top: 6px;
            line-height: 1.15;
        }}

        .dmp-kpi-sub {{
            font-size: 0.78rem;
            color: var(--dmp-muted);
            margin-top: 6px;
        }}

        /* Live status dot & pill */
        .dmp-status-pill {{
            display: inline-flex;
            align-items: center;
            gap: 8px;
            padding: 4px 10px;
            border-radius: 999px;
            font-size: 0.75rem;
            font-weight: 600;
            background: rgba(15, 23, 42, 0.85);
            border: 1px solid var(--dmp-border);
            color: var(--dmp-text);
        }}

        .dmp-dot {{
            width: 8px;
            height: 8px;
            border-radius: 50%;
            display: inline-block;
            flex-shrink: 0;
        }}
        .dmp-dot-green {{
            background: var(--dmp-green);
            animation: dmpPulseGreen 2s infinite;
        }}
        .dmp-dot-amber {{
            background: var(--dmp-amber);
            animation: dmpPulseAmber 2s infinite;
        }}
        .dmp-dot-red {{
            background: var(--dmp-red);
            animation: dmpPulseRed 1.6s infinite;
        }}
        .dmp-dot-slate {{
            background: #64748B;
        }}

        /* Password strength bar */
        .dmp-strength-track {{
            width: 100%;
            height: 6px;
            border-radius: 999px;
            background: rgba(148, 163, 184, 0.16);
            overflow: hidden;
            margin: 6px 0 4px 0;
        }}
        .dmp-strength-fill {{
            height: 100%;
            border-radius: 999px;
            transition: width 0.25s ease, background 0.25s ease;
        }}

        /* Buttons & inputs */
        .stButton > button, .stFormSubmitButton > button {{
            border-radius: 10px !important;
            border: 1px solid var(--dmp-border) !important;
            transition: transform 0.15s ease, border-color 0.2s ease, box-shadow 0.2s ease !important;
        }}
        .stButton > button:hover, .stFormSubmitButton > button:hover {{
            border-color: var(--dmp-border-accent) !important;
            box-shadow: 0 0 16px rgba(56, 189, 248, 0.18) !important;
        }}
        button[kind="primary"] {{
            background: linear-gradient(135deg, #0284C7 0%, {ACCENT_COLOR} 100%) !important;
            color: #04101D !important;
            font-weight: 700 !important;
            border: none !important;
        }}

        /* Clean dataframe & expanders */
        div[data-testid="stExpander"] {{
            background: var(--dmp-surface);
            border: 1px solid var(--dmp-border);
            border-radius: var(--dmp-radius);
        }}

        /* Mobile responsiveness */
        @media (max-width: 768px) {{
            .block-container {{
                padding-left: 0.85rem;
                padding-right: 0.85rem;
                padding-top: 1rem;
            }}
            .dmp-kpi-grid {{
                grid-template-columns: repeat(2, minmax(0, 1fr));
                gap: 10px;
            }}
            .dmp-kpi-value {{
                font-size: 1.35rem;
            }}
        }}
        @media (max-width: 440px) {{
            .dmp-kpi-grid {{
                grid-template-columns: 1fr;
            }}
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def status_pill_html(label: str, state: str = "green") -> str:
    """Return an HTML live-pulsing status badge with safely escaped label."""
    tone = state if state in ("green", "amber", "red", "slate") else "slate"
    safe_label = html.escape(label)
    return (
        f'<span class="dmp-status-pill">'
        f'<span class="dmp-dot dmp-dot-{tone}"></span>'
        f"<span>{safe_label}</span>"
        f"</span>"
    )
