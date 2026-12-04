"""Main Streamlit entrypoint for DevOps Monitor Pro."""

import streamlit as st

from api.client import APIClient, evaluate_password_strength
from components.hero_3d import render_3d_network_hero
from components.styles import inject_global_styles, status_pill_html
from config import APP_NAME, APP_TAGLINE
from pages import alerts, dashboard, deployments, logs, servers
from services.data_service import invalidate_data_cache

PAGES = {
    "Dashboard": "📊",
    "Servers & Metrics": "🖥️",
    "CI/CD & Deployments": "🚀",
    "Logs": "📜",
    "Alerts": "🚨",
}


def _init_session_state() -> None:
    defaults = {
        "token": None,
        "refresh_token": None,
        "user": None,
        "page": "Dashboard",
        "pending_page": None,
        "auth_mode": "login",
        "auth_prefill_email": "",
        "selected_server": None,
        "cache_nonce": 0,
        "auto_refresh": False,
        "login_notice": None,
    }
    for key, default in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = default


def _render_password_strength(password: str) -> None:
    """Display a real-time password strength bar and requirement checklist."""
    if not password:
        st.caption("Use 8+ chars with uppercase, lowercase, number, and symbol.")
        return

    info = evaluate_password_strength(password)
    score = info["score"]
    pct = max(12, int((score / 5) * 100))
    color_map = {
        "Weak": "#EF4444",
        "Fair": "#F59E0B",
        "Good": "#38BDF8",
        "Strong": "#10B981",
        "Too Long (max 72 bytes)": "#EF4444",
    }
    bar_color = color_map.get(info["label"], "#38BDF8")

    st.markdown(
        f'<div class="dmp-strength-track">'
        f'  <div class="dmp-strength-fill" style="width:{pct}%;background:{bar_color};"></div>'
        f"</div>"
        f'<div style="font-size:0.78rem;color:{bar_color};font-weight:600;">'
        f'Strength: {info["label"]}'
        f"</div>",
        unsafe_allow_html=True,
    )

    checks = info["checks"]
    req_labels = [
        ("min_length", "8+ chars"),
        ("uppercase", "Uppercase"),
        ("lowercase", "Lowercase"),
        ("digit", "Number"),
        ("special", "Symbol"),
    ]
    summary = "  ·  ".join(
        f"{'✓' if checks[k] else '○'} {lbl}" for k, lbl in req_labels
    )
    st.caption(summary)


def _render_auth_view(api: APIClient) -> None:
    """Render the 3D hero and Sign In / Sign Up authentication experience."""
    render_3d_network_hero(
        title=APP_NAME,
        subtitle=APP_TAGLINE,
        height=200,
    )

    _, center_col, _ = st.columns([1, 2.1, 1])
    with center_col:
        mode_cols = st.columns(2)
        with mode_cols[0]:
            if st.button(
                "Sign In",
                type="primary" if st.session_state.auth_mode == "login" else "secondary",
                use_container_width=True,
                key="switch_to_login",
            ):
                st.session_state.auth_mode = "login"
                st.session_state.login_notice = None
                st.rerun()
        with mode_cols[1]:
            if st.button(
                "Sign Up",
                type="primary" if st.session_state.auth_mode == "signup" else "secondary",
                use_container_width=True,
                key="switch_to_signup",
            ):
                st.session_state.auth_mode = "signup"
                st.session_state.login_notice = None
                st.rerun()

        if st.session_state.get("login_notice"):
            st.success(st.session_state.pop("login_notice"))

        if st.session_state.auth_mode == "login":
            with st.container(border=True):
                st.markdown("#### Operator Sign In")
                email = st.text_input(
                    "Email Address",
                    value=st.session_state.get("auth_prefill_email") or "",
                    placeholder="operator@company.com",
                    key="login_email",
                )
                password = st.text_input(
                    "Password",
                    type="password",
                    placeholder="Enter your password",
                    key="login_password",
                )

                if st.button("Sign In", type="primary", use_container_width=True, key="login_submit"):
                    result = api.login(email, password)
                    if result.ok:
                        st.session_state.auth_prefill_email = ""
                        st.rerun()
                    elif result.code == "ACCOUNT_NOT_FOUND":
                        st.session_state["unregistered_email"] = email.strip().lower()
                    else:
                        st.session_state.pop("unregistered_email", None)
                        st.error(result.message)

                if st.session_state.get("unregistered_email"):
                    st.error("Account not registered. Please sign up first")
                    if st.button(
                        "Sign Up",
                        type="primary",
                        use_container_width=True,
                        key="cta_signup_from_login",
                    ):
                        st.session_state.auth_prefill_email = st.session_state.pop(
                            "unregistered_email", ""
                        )
                        st.session_state.auth_mode = "signup"
                        st.rerun()
        else:
            with st.container(border=True):
                st.markdown("#### Create Operator Account")
                full_name = st.text_input(
                    "Full Name",
                    placeholder="Alex Rivera",
                    key="reg_name",
                )
                reg_email = st.text_input(
                    "Email Address",
                    value=st.session_state.get("auth_prefill_email") or "",
                    placeholder="operator@company.com",
                    key="reg_email",
                )
                reg_username = st.text_input(
                    "Username (optional)",
                    placeholder="Auto-generated from name/email if left blank",
                    key="reg_username",
                )
                reg_password = st.text_input(
                    "Password",
                    type="password",
                    placeholder="Create a strong password",
                    key="reg_password",
                )
                _render_password_strength(reg_password)

                reg_confirm = st.text_input(
                    "Confirm Password",
                    type="password",
                    placeholder="Re-enter your password",
                    key="reg_confirm",
                )

                if st.button("Create Account", type="primary", use_container_width=True, key="reg_submit"):
                    res = api.register(
                        name=full_name,
                        email=reg_email,
                        password=reg_password,
                        confirm_password=reg_confirm,
                        username=reg_username,
                    )
                    if res.ok:
                        st.session_state.pop("unregistered_email", None)
                        st.session_state.auth_prefill_email = reg_email.strip().lower()
                        st.session_state.auth_mode = "login"
                        st.session_state.login_notice = res.message
                        st.rerun()
                    else:
                        st.error(res.message)


def _render_sidebar(api: APIClient) -> None:
    """Render clean icon navigation sidebar with live session badge and logout."""
    with st.sidebar:
        st.markdown(f"### ⚡ {APP_NAME}")
        st.caption("Infrastructure & Telemetry")
        st.divider()

        if st.session_state.token:
            user = st.session_state.user
            if not user:
                api.get_user_details()
                user = st.session_state.user or {}

            display_name = user.get("full_name") or user.get("username") or "Operator"
            email = user.get("email", "")
            st.markdown(status_pill_html("Session Live", "green"), unsafe_allow_html=True)
            st.markdown(f"**{display_name}**")
            if email:
                st.caption(email)

            st.divider()

            # Apply cross-page navigation requests BEFORE instantiating the radio widget
            pending = st.session_state.pop("pending_page", None)
            if pending in PAGES:
                st.session_state["page"] = pending

            st.radio(
                "Navigation",
                list(PAGES.keys()),
                key="page",
                format_func=lambda name: f"{PAGES[name]}  {name}",
                label_visibility="collapsed",
            )

            st.divider()
            st.toggle("Live Auto-Refresh (30s)", key="auto_refresh")

            col_ref, col_out = st.columns(2)
            with col_ref:
                if st.button("↻ Refresh", use_container_width=True):
                    invalidate_data_cache()
                    st.rerun()
            with col_out:
                if st.button("Logout", use_container_width=True):
                    api.clear_session()
                    st.rerun()
        else:
            st.markdown(status_pill_html("Auth Required", "amber"), unsafe_allow_html=True)
            st.caption("Sign in or create an account to monitor your infrastructure.")


def main() -> None:
    st.set_page_config(
        page_title=APP_NAME,
        page_icon="⚡",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    inject_global_styles()
    _init_session_state()

    api = APIClient()
    _render_sidebar(api)

    if not st.session_state.token:
        _render_auth_view(api)
        return

    active_page = st.session_state.get("page", "Dashboard")
    if active_page == "Dashboard":
        dashboard.render(api)
    elif active_page == "Servers & Metrics":
        servers.render(api)
    elif active_page == "CI/CD & Deployments":
        deployments.render(api)
    elif active_page == "Logs":
        logs.render(api)
    elif active_page == "Alerts":
        alerts.render(api)


if __name__ == "__main__":
    main()
