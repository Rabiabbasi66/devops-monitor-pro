import os

from dotenv import load_dotenv

load_dotenv()

# Production FastAPI backend (never localhost, never this app's own origin).
_PRODUCTION_API_URL = "https://devops-monitor-pro.vercel.app/api"

APP_NAME = "DevOps Monitor Pro"
APP_TAGLINE = "Real-Time Infrastructure, CI/CD & Telemetry Command Center"
ACCENT_COLOR = "#38BDF8"  # Single electric-cyan accent for 2025/26 dark glass UI
AUTO_REFRESH_SECONDS = 30
GITHUB_REPO = "Rabiabbasi66/devops-monitor-pro"
DEFAULT_AGENT_DOWNLOAD_URL = (
    f"https://github.com/{GITHUB_REPO}/releases/latest"
)


def _secrets_api_url():
    """Read API_URL from Streamlit secrets when running inside Streamlit."""
    try:
        import streamlit as st

        if "API_URL" in st.secrets:
            return str(st.secrets["API_URL"]).strip()
    except Exception:
        # No Streamlit runtime or no secrets configured (local dev, CI, tools).
        pass
    return None


def _resolve_api_url():
    """Resolve API base URL: st.secrets -> API_URL env -> production fallback."""
    api_url = _secrets_api_url() or os.getenv("API_URL") or _PRODUCTION_API_URL
    # The client builds URLs as f"{API_URL}{path}"; normalize a trailing slash
    # out of the configured value so we never emit "//" path segments.
    return api_url.strip().rstrip("/")


API_URL = _resolve_api_url()
