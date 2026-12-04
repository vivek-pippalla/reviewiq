from __future__ import annotations

from decimal import Decimal
from typing import Any

import streamlit as st

from frontend.api_client.schemas import MetricDTO, MetricsDTO


def metric_value(metric: MetricDTO) -> str:
    if metric.status == "empty":
        return "0" if metric.unit == "reviews" else "N/A"
    if metric.status == "unavailable" or metric.value is None:
        return "N/A"
    value: Decimal = metric.value
    if metric.unit == "percent":
        return f"{value:.1f}%"
    if metric.unit == "rating":
        return f"{value:.2f} / 5"
    return f"{value:,.0f}"


def metrics_table(
    metrics: MetricsDTO,
    *,
    title: str = "SQL-backed metrics",
    product_names: dict[str, str] | None = None,
) -> None:
    st.subheader(title)
    if not metrics.rows:
        st.info("No metric rows were returned for these filters.")
        return
    rows: list[dict[str, Any]] = []
    for row in metrics.rows:
        rows.append(
            {
                "Metric": row.metric_id.replace("_", " ").title(),
                "Value": metric_value(row),
                "Numerator": f"{row.numerator:,}" if row.numerator is not None else "—",
                "Denominator": f"{row.denominator:,}",
                "Status": row.status,
                "Product": product_names.get(str(row.product_id), str(row.product_id))
                if row.product_id and product_names
                else str(row.product_id)
                if row.product_id
                else "All selected",
                "Aspect": row.aspect or "—",
                "Period (UTC)": row.period.isoformat() if row.period else "—",
            }
        )
    st.table(rows)
    if metrics.catalog == "trends":
        trend_rows = [
            row
            for row in metrics.rows
            if row.metric_id == "total_reviews" and row.period and row.value is not None
        ]
        if trend_rows:
            st.markdown("#### Review volume by period")
            st.line_chart(
                [
                    {"Period (UTC)": row.period, "Reviews": float(row.value)}
                    for row in trend_rows
                ],
                x="Period (UTC)",
                y="Reviews",
            )
    else:
        count_rows = [
            row
            for row in metrics.rows
            if row.metric_id
            in {
                "negative_reviews",
                "positive_reviews",
                "mixed_reviews",
                "unknown_reviews",
            }
            and row.value is not None
        ]
        if count_rows:
            st.markdown("#### Review outcome counts")
            st.bar_chart(
                [
                    {
                        "Group": f"{row.metric_id.replace('_reviews', '').title()} · "
                        f"{product_names.get(str(row.product_id), str(row.product_id)) if row.product_id and product_names else str(row.product_id)[:8] if row.product_id else 'selected'}",
                        "Reviews": float(row.value),
                    }
                    for row in count_rows
                ],
                x="Group",
                y="Reviews",
            )
    st.caption(
        f"Source: SQL catalog `{metrics.catalog}` · {metrics.query_version}. "
        f"{metrics.selection}. Window: {metrics.window}. Data as of {metrics.data_as_of.isoformat()}."
    )
