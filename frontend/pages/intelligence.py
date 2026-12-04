from __future__ import annotations

from datetime import date, timedelta

import streamlit as st

from frontend.api_client.schemas import IntelligenceDTO, ProductPageDTO
from frontend.components.citations import citation_viewer
from frontend.components.common import DEFAULT_PIPELINE, perform
from frontend.components.metrics import metrics_table
from frontend.session import client


def render() -> None:
    st.title("Customer intelligence")
    st.write(
        "Ask a supported customer question. SQL metrics and retrieved review evidence are returned as separate outputs."
    )
    st.caption(
        "SQL examples: ‘How many reviews?’, ‘What percent are negative?’, "
        "‘Review trends’, ‘Aspect metrics’, and ‘Compare products’. "
        "For cited feedback, ask ‘Why do customers mention battery problems?’ "
        "and use the exact aspect key from Review records, such as battery_life. "
        "Product and date fields scope every question. "
        "After import, index the review. For aspect questions, also queue enrichment "
        "in Review records and check that the requested aspect was saved for the selected pipeline."
    )
    with client() as api:
        products = perform(
            lambda: api.get("/api/v1/products", ProductPageDTO, {"limit": 100})
        )
        if products is None:
            return
        choices = {
            f"{p.name} · {p.external_product_id}": str(p.id) for p in products.items
        }
        with st.form("intelligence_question"):
            question = st.text_input(
                "Question", placeholder="Why do customers mention battery problems?"
            )
            aspect = st.text_input("Optional aspect key", placeholder="battery_life")
            selected = st.multiselect("Products (leave empty for all)", list(choices))
            columns = st.columns(2)
            date_from = columns[0].date_input(
                "From (UTC)", value=date.today() - timedelta(days=365)
            )
            date_to = columns[1].date_input("To (UTC, exclusive)", value=date.today())
            pipeline = st.text_input("Pipeline version", value=DEFAULT_PIPELINE)
            submitted = st.form_submit_button("Ask ReviewIQ", type="primary")
        if not submitted:
            st.info(
                "Try a fixed SQL question such as “Review counts” or a review question such as “Why do customers mention battery problems?”"
            )
            return
        if not question.strip() or date_to <= date_from:
            st.error("Enter a question and an increasing date range.")
            return
        params = {
            "question": question.strip(),
            "pipeline_version": pipeline.strip(),
            "product_ids": [choices[item] for item in selected],
            "date_from": f"{date_from.isoformat()}T00:00:00+00:00",
            "date_to": f"{date_to.isoformat()}T00:00:00+00:00",
            "aspect": aspect.strip() or None,
            "bucket": "month",
        }
        result = perform(
            lambda: api.post("/api/v1/intelligence/ask", IntelligenceDTO, params)
        )
        if result is None:
            return
        status_text = result.status.replace("_", " ").title()
        if result.status == "answered":
            st.success(f"Request completed · {status_text}")
        elif result.status in {"unsupported", "insufficient_evidence"}:
            st.info(
                f"{status_text}. The API did not return an answer for this request."
            )
        else:
            st.warning(
                f"{status_text}. Any returned SQL metrics remain available below."
            )
        if result.sql_metrics:
            metrics_table(result.sql_metrics, title="Authoritative SQL results")
        if result.qualitative_text:
            st.markdown("### Retrieved review explanation")
            st.write(result.qualitative_text)
        evidence = result.citations or result.consulted_sources
        if evidence:
            citation_viewer(evidence)
        if result.extractive_evidence:
            st.markdown("#### Extractive evidence returned after generation failure")
            st.dataframe(result.extractive_evidence, hide_index=True, width="stretch")
        if result.limitations:
            with st.expander("Method and limitations"):
                for item in result.limitations:
                    st.write("• " + item)
        st.caption(f"Intent: {result.intent} · status: {result.status}")
