from __future__ import annotations

import streamlit as st

from frontend.api_client.schemas import MetricsDTO, ProductPageDTO
from frontend.components.common import filters_form, page_controls, page_cursor, perform
from frontend.components.metrics import metrics_table
from frontend.session import client


def render() -> None:
    st.title("Customer Review Intelligence")
    st.write("A live view of review outcomes returned by the ReviewIQ API.")
    with client() as api:
        products = perform(
            lambda: api.get(
                "/api/v1/products",
                ProductPageDTO,
                {"limit": 100, "cursor": page_cursor("overview_products")},
            )
        )
        if products is None:
            return
        page_controls("overview_products", products.next_cursor)
        product_names = {str(product.id): product.name for product in products.items}
        filters = filters_form("overview", products.items)
        if filters:
            with st.spinner("Loading typed SQL metrics…"):
                overview_result = perform(
                    lambda: api.get("/api/v1/analytics/overview", MetricsDTO, filters)
                )
                if overview_result:
                    metrics_table(
                        overview_result,
                        title="Overview from SQL",
                        product_names=product_names,
                    )
                aspect_result = perform(
                    lambda: api.get("/api/v1/analytics/aspects", MetricsDTO, filters)
                )
                if aspect_result:
                    metrics_table(
                        aspect_result,
                        title="Aspect complaints",
                        product_names=product_names,
                    )
                trend_result = perform(
                    lambda: api.get("/api/v1/analytics/trends", MetricsDTO, filters)
                )
                if trend_result:
                    metrics_table(
                        trend_result, title="Review trends", product_names=product_names
                    )
                if len(filters["product_ids"]) == 2:
                    compare_result = perform(
                        lambda: api.get(
                            "/api/v1/analytics/compare", MetricsDTO, filters
                        )
                    )
                    if compare_result:
                        metrics_table(
                            compare_result,
                            title="Two-product comparison",
                            product_names=product_names,
                        )
                else:
                    st.info("Select exactly two products above to load a comparison.")
        ready = perform(lambda: api.raw_get("/health/ready", authenticated=False))
        if ready is not None:
            status = ready.get("status", "unknown")
            checks = ready.get("checks") or {}
            if status == "ok":
                st.success("API, PostgreSQL and Redis are ready.")
            else:
                st.warning("One or more backend services are unavailable.")
            st.json({"status": status, "checks": checks}, expanded=False)
