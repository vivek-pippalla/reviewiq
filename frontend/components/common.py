from __future__ import annotations

from datetime import UTC, datetime
from hashlib import sha256
import json
from typing import Any

import streamlit as st

from frontend.api_client import ApiError, ApiTransportError
from frontend.session import render_api_error

DEFAULT_PIPELINE = "overall-bilstm-absa-1"


def perform(action: Any) -> Any | None:
    try:
        with st.spinner("Contacting FastAPI…"):
            return action()
    except (ApiError, ApiTransportError) as error:
        render_api_error(error)
        return None


def product_select(products: list[Any], label: str, *, key: str) -> str | None:
    if not products:
        st.info("No products are available yet.")
        return None
    names = {f"{p.name} · {p.external_product_id}": str(p.id) for p in products}
    selected = st.selectbox(label, list(names), key=key)
    return names[selected]


def filters_form(
    prefix: str, products: list[Any] | None = None
) -> dict[str, Any] | None:
    with st.form(f"{prefix}_filters"):
        pipeline = st.text_input(
            "Pipeline version", value=DEFAULT_PIPELINE, key=f"{prefix}_pipeline"
        )
        options: dict[str, str] = {}
        for product in products or []:
            options[f"{product.name} · {product.external_product_id}"] = str(product.id)
        selected = st.multiselect(
            "Products (leave empty for all)", list(options), key=f"{prefix}_products"
        )
        start, end = st.columns(2)
        date_from = start.date_input(
            "From (UTC)",
            value=datetime.now(UTC).date().replace(month=1, day=1),
            key=f"{prefix}_from",
        )
        date_to = end.date_input(
            "To (UTC, exclusive)", value=datetime.now(UTC).date(), key=f"{prefix}_to"
        )
        bucket = st.selectbox("Trend bucket", ["month", "day"], key=f"{prefix}_bucket")
        submitted = st.form_submit_button("Load metrics", type="primary")
    if not submitted:
        return None
    if date_to <= date_from:
        st.error("The end date must be after the start date.")
        return None
    product_ids = [options[name] for name in selected]
    return {
        "pipeline_version": pipeline.strip(),
        "product_ids": product_ids,
        "date_from": f"{date_from.isoformat()}T00:00:00+00:00",
        "date_to": f"{date_to.isoformat()}T00:00:00+00:00",
        "bucket": bucket,
    }


def stable_idempotency_key(user_id: str, scope: str, payload: Any) -> str:
    encoded = json.dumps(
        [user_id, scope, payload], sort_keys=True, default=str, ensure_ascii=False
    ).encode("utf-8")
    return "ui-" + sha256(encoded).hexdigest()[:48]


def page_cursor(name: str) -> str | None:
    stack = st.session_state.setdefault(f"reviewiq_{name}_cursor_stack", [None])
    return stack[-1]


def page_controls(name: str, next_cursor: Any) -> None:
    stack_key = f"reviewiq_{name}_cursor_stack"
    stack = st.session_state.setdefault(stack_key, [None])
    if next_cursor is None and len(stack) <= 1:
        return
    previous, next_column = st.columns(2)
    if len(stack) > 1 and previous.button("Previous page", key=f"{name}_previous"):
        stack.pop()
        st.rerun()
    if next_cursor is not None and next_column.button("Next page", key=f"{name}_next"):
        stack.append(str(next_cursor))
        st.rerun()
