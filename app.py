from __future__ import annotations

import hmac
import os
import streamlit as st

import ui
from building_service import get_building

st.set_page_config(
    page_title="Smart Campus Energy",
    page_icon=":material/apartment:",
    layout="wide",
    initial_sidebar_state="expanded",
)
ui.apply_style()

building = get_building()


def _setting(name: str) -> str | None:
    """Read an environment override, then fall back to Streamlit Secrets."""
    value = os.environ.get(name)
    if value and value.strip():
        return value.strip()
    try:
        value = st.secrets.get(name)
    except Exception:
        value = None
    return str(value).strip() if value is not None and str(value).strip() else None


def _credentials_match(username: str, password: str) -> bool:
    expected_username = _setting("ADMIN_USERNAME")
    expected_password = _setting("ADMIN_PASSWORD")
    if not expected_username or not expected_password:
        return False
    return hmac.compare_digest(username.strip(), expected_username) and hmac.compare_digest(
        password, expected_password
    )


admin_page = st.Page(
    "views/admin_dashboard.py",
    title="Admin dashboard",
    icon=":material/admin_panel_settings:",
)
campus_page = st.Page("views/campus_dashboard.py", title="Campus dashboard", default=True)
building_page = st.Page("views/smart_building.py", title="Building controls")
temp_page = st.Page("views/temperature_monitor.py", title="Temperature analytics")
energy_page = st.Page("views/energy_intelligence.py", title="Energy intelligence")

# Persistent administrator sign-in panel in the left sidebar.
with st.sidebar:
    # Override Streamlit's default light/white alert styling inside the sidebar
    # so the signed-in banner and any notices stay dark/teal with high contrast.
    st.markdown(
        """
        <style>
        section[data-testid="stSidebar"] [data-testid="stAlert"],
        section[data-testid="stSidebar"] .stAlert,
        section[data-testid="stSidebar"] div[role="alert"] {
            background: rgba(15, 23, 42, 0.35) !important;
            background-color: rgba(15, 23, 42, 0.35) !important;
            border: 1px solid rgba(255, 255, 255, 0.28) !important;
            border-radius: 10px !important;
            color: #f0fdfa !important;
            box-shadow: none !important;
        }
        section[data-testid="stSidebar"] [data-testid="stAlert"] *,
        section[data-testid="stSidebar"] .stAlert *,
        section[data-testid="stSidebar"] div[role="alert"] * {
            color: #f0fdfa !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    st.markdown("## Smart Campus")
    st.caption("Energy management platform")
    st.divider()
    st.markdown("### Administrator sign in")

    if st.session_state.get("is_admin", False):
        st.markdown(
            '<div class="admin-signed-in-box">Signed in as administrator</div>',
            unsafe_allow_html=True,
        )
        st.caption(f"Username: {st.session_state.get('admin_username', 'admin')}")
        st.page_link(admin_page, label="Open Admin dashboard", icon=":material/admin_panel_settings:")
        if st.button("Sign out", key="sidebar_sign_out", use_container_width=True):
            st.session_state.is_admin = False
            st.session_state.pop("admin_username", None)
            st.session_state.show_forgot_password = False
            st.rerun()
    else:
        with st.form("administrator_login_form", clear_on_submit=True):
            username = st.text_input("Username", placeholder="Administrator username")
            password = st.text_input(
                "Password", type="password", placeholder="Administrator password"
            )
            submitted = st.form_submit_button("Sign in", use_container_width=True)

        if submitted:
            if _credentials_match(username, password):
                st.session_state.is_admin = True
                st.session_state.admin_username = username.strip()
                st.session_state.show_forgot_password = False
                building.event(
                    "Administrator signed in", kind="admin", user=username.strip()
                )
                st.switch_page(admin_page)
            elif not _setting("ADMIN_USERNAME") or not _setting("ADMIN_PASSWORD"):
                st.error("Administrator login is not configured. See setup instructions below.")
            else:
                st.error("Incorrect password. Username or password is incorrect.")

        if st.button("Forgot password?", key="forgot_password_button", use_container_width=True):
            st.session_state.show_forgot_password = not st.session_state.get(
                "show_forgot_password", False
            )

        if st.session_state.get("show_forgot_password", False):
            recovery_email = _setting("ADMIN_RECOVERY_EMAIL")
            st.info(
                "For security, password recovery is handled by the application owner. "
                + (
                    f"Contact the administrator at {recovery_email}."
                    if recovery_email
                    else "Contact the person who manages this Streamlit app and ask them to update ADMIN_PASSWORD in the app Secrets."
                )
            )

        if not _setting("ADMIN_USERNAME") or not _setting("ADMIN_PASSWORD"):
            st.warning(
                "Login is not configured. Add ADMIN_USERNAME and ADMIN_PASSWORD to "
                "Streamlit Secrets."
            )

pages = st.navigation(
    {
        "Administration": [admin_page],
        "Campus operations": [
            campus_page,
            building_page,
            temp_page,
            energy_page,
        ],
    },
    position="sidebar",
)
pages.run()