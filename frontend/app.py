"""Single Streamlit presentation app for the ReviewIQ FastAPI service."""

from __future__ import annotations

import streamlit as st

from frontend.navigation import pages_for_role
from frontend.session import load_user, login_form, sidebar

st.set_page_config(
    page_title="ReviewIQ",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

user = load_user()
if user is None:
    login_form()
    st.stop()

sidebar(user)
navigation = st.navigation(pages_for_role(user.role), position="sidebar")
navigation.run()
