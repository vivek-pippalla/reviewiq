"""Per-browser Streamlit authentication state."""

from __future__ import annotations

import os
from datetime import UTC, datetime, timedelta

import streamlit as st

from frontend.api_client import ApiClient, ApiError, ApiTransportError
from frontend.api_client.client import login
from frontend.api_client.schemas import UserDTO

TOKEN_KEY = "reviewiq_access_token"
EXPIRY_KEY = "reviewiq_token_expires_at"
USER_KEY = "reviewiq_user"
API_URL_KEY = "reviewiq_api_url"


def api_url() -> str:
    return str(
        st.session_state.get(API_URL_KEY)
        or os.environ.get("REVIEWIQ_API_URL", "http://localhost:8000")
    )


def clear_session() -> None:
    for key in list(st.session_state.keys()):
        if key.startswith("reviewiq_") and key != API_URL_KEY:
            st.session_state.pop(key, None)


def session_expired() -> bool:
    value = st.session_state.get(EXPIRY_KEY)
    if not value:
        return True
    try:
        return datetime.now(UTC) >= datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return True


def authenticated() -> bool:
    has_token = bool(st.session_state.get(TOKEN_KEY))
    if has_token and session_expired():
        clear_session()
        st.session_state["reviewiq_expired_notice"] = True
        return False
    if not has_token:
        return False
    return True


def client() -> ApiClient:
    return ApiClient(api_url(), st.session_state.get(TOKEN_KEY))


def login_form() -> None:
    st.title("ReviewIQ")
    st.caption("Review Intelligence and support operations")
    if st.session_state.pop("reviewiq_expired_notice", False):
        st.info("Your session expired. Sign in again to continue.")
    with st.form("login_form", clear_on_submit=True):
        email = st.text_input(
            "Email", autocomplete="username", key="reviewiq_login_email"
        )
        password = st.text_input(
            "Password",
            type="password",
            autocomplete="current-password",
            key="reviewiq_password_widget",
        )
        submitted = st.form_submit_button("Sign in", type="primary", width="stretch")
    if submitted:
        try:
            token = login(api_url(), email.strip(), password)
            st.session_state.pop("reviewiq_expired_notice", None)
            st.session_state[TOKEN_KEY] = token.access_token
            st.session_state[EXPIRY_KEY] = (
                datetime.now(UTC) + timedelta(seconds=token.expires_in)
            ).isoformat()
            st.rerun()
        except ApiError as error:
            message = (
                "Sign-in failed. Check your credentials or account status."
                if error.status_code in {401, 403}
                else f"FastAPI returned {error.status_code} ({error.code})."
            )
            st.error(message)
            if error.request_id:
                st.caption(f"Request ID: {error.request_id}")
        except ApiTransportError as error:
            st.error(str(error))


def load_user() -> UserDTO | None:
    if not authenticated():
        return None
    try:
        with client() as api:
            user = api.get("/api/v1/auth/me", UserDTO)
        st.session_state[USER_KEY] = user.model_dump(mode="json")
        return user
    except ApiError as error:
        if error.status_code in {401, 403}:
            clear_session()
            st.session_state["reviewiq_expired_notice"] = True
            return None
        st.error(f"Could not verify your session ({error.status_code}: {error.code}).")
        if error.request_id:
            st.caption(f"Request ID: {error.request_id}")
        return None
    except ApiTransportError as error:
        st.error(str(error))
        return None


def sidebar(user: UserDTO) -> None:
    st.sidebar.markdown("### ReviewIQ")
    st.sidebar.caption(f"{user.email} · {user.role.title()}")
    if st.sidebar.button("Sign out", key="sign_out", width="stretch"):
        clear_session()
        st.rerun()


def render_api_error(error: Exception) -> None:
    if isinstance(error, ApiError):
        if error.status_code == 401:
            clear_session()
            st.warning("Your sign-in expired. Please sign in again.")
            st.rerun()
        if error.code == "unsupported_edit":
            st.error(
                "The edit must use one of the listed opening and closing lines and "
                "preserve every cited passage, including whitespace."
            )
        else:
            st.error(f"FastAPI returned {error.status_code} ({error.code}).")
        if error.request_id:
            st.caption(f"Request ID: {error.request_id}")
    elif isinstance(error, ApiTransportError):
        st.error(str(error))
    else:
        st.error("The response could not be displayed. Please refresh and try again.")
