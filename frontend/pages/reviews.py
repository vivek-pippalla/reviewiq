from __future__ import annotations

import streamlit as st

from frontend.api_client.schemas import (
    AcceptedJobDTO,
    JobDTO,
    JobPageDTO,
    JobRecordPageDTO,
    ProductDTO,
    ProductPageDTO,
    ReviewPageDTO,
)
from frontend.components.common import (
    DEFAULT_PIPELINE,
    page_controls,
    page_cursor,
    perform,
    product_select,
    stable_idempotency_key,
)
from frontend.session import client


def _job_panel(api, job_id: str, is_admin: bool) -> None:
    st.markdown("### Import job")
    if st.button("Refresh job status", key="refresh_job"):
        st.session_state["reviewiq_job_id"] = job_id
    job = perform(lambda: api.get(f"/api/v1/jobs/{job_id}", JobDTO))
    if job is None:
        return
    st.write(f"**{job.kind.replace('_', ' ').title()} · {job.state.title()}**")
    count_cols = st.columns(4)
    for col, label, value in zip(
        count_cols,
        ("Accepted", "Duplicates", "Rejected", "Conflicts"),
        (
            job.accepted_count,
            job.duplicate_count,
            job.rejected_count,
            job.conflict_count,
        ),
    ):
        col.metric(label, value if value is not None else "Pending")
    st.caption(
        f"Job {job.id} · created {job.created_at.isoformat()} · source {job.source_system}"
    )
    record_params = {"limit": 100, "cursor": page_cursor(f"job_records_{job_id}")}
    records = perform(
        lambda: api.get(
            f"/api/v1/jobs/{job_id}/records", JobRecordPageDTO, record_params
        )
    )
    if records and records.items:
        st.dataframe(
            [row.model_dump(mode="json") for row in records.items],
            hide_index=True,
            width="stretch",
        )
    elif records:
        st.info("Row outcomes are not available yet.")
    if records:
        page_controls(f"job_records_{job_id}", records.next_cursor)
    if (
        is_admin
        and job.state in {"failed", "partial"}
        and st.button("Retry failed rows", key="retry_import")
    ):
        retry = perform(
            lambda: api.post(
                f"/api/v1/jobs/{job_id}/retry", AcceptedJobDTO, {"mode": "failed_only"}
            )
        )
        if retry:
            st.success(f"Retry queued: {retry.job_id} · {retry.state}")


def render() -> None:
    st.title("Products and reviews")
    st.write(
        "Manage the catalog, submit review CSV files and inspect persisted import outcomes."
    )
    with client() as api:
        user = st.session_state.get("reviewiq_user", {})
        is_admin = user.get("role") == "admin"
        if is_admin:
            st.subheader("Review search indexing")
            st.caption(
                "Background job; at most 20 reviews are processed per submission."
            )
            if st.button("Index pending reviews", key="queue_review_index"):
                queued = perform(lambda: api.post_raw("/api/v1/reviews/index", {}))
                if queued:
                    st.session_state["reviewiq_index_job_id"] = queued["job_id"]
                    st.success(f"Review indexing queued · {queued['job_id']}")
            index_job_id = st.session_state.get("reviewiq_index_job_id")
            if index_job_id:
                index_job = perform(
                    lambda: api.get(f"/api/v1/jobs/{index_job_id}", JobDTO)
                )
                if index_job:
                    st.write(f"Review indexing · {index_job.state.title()}")
                    if index_job.result_count is not None:
                        st.write(f"Reviews indexed: {index_job.result_count}")
                    if index_job.last_error_code:
                        st.error(f"Indexing failed · {index_job.last_error_code}")
        products_page = perform(
            lambda: api.get(
                "/api/v1/products",
                ProductPageDTO,
                {"limit": 100, "cursor": page_cursor("catalog_products")},
            )
        )
        if products_page is None:
            return
        products = products_page.items
        tab_catalog, tab_import, tab_review = st.tabs(
            ["Catalog", "Upload reviews", "Review records"]
        )
        with tab_catalog:
            if products:
                st.dataframe(
                    [p.model_dump(mode="json") for p in products],
                    hide_index=True,
                    width="stretch",
                )
            else:
                st.info("No products are available.")
            page_controls("catalog_products", products_page.next_cursor)
            if is_admin:
                with st.expander("Add product"):
                    with st.form("create_product"):
                        external_id = st.text_input("External product ID")
                        name = st.text_input("Product name")
                        category = st.text_input("Category (optional)")
                        description = st.text_area("Description (optional)")
                        submit = st.form_submit_button("Create product", type="primary")
                    if submit:
                        body = {"external_product_id": external_id, "name": name}
                        if category.strip():
                            body["category"] = category.strip()
                        if description.strip():
                            body["description"] = description.strip()
                        created = perform(
                            lambda: api.post("/api/v1/products", ProductDTO, body)
                        )
                        if created:
                            st.success(f"Created {created.name}.")
                            st.rerun()
        with tab_import:
            st.caption(
                "Expected CSV columns: external_review_id, product_external_id, review_text, rating. Optional: reviewed_at, source."
            )
            with st.form("review_upload"):
                source = st.text_input("Source system", value="demo")
                file = st.file_uploader("Reviews CSV", type=["csv"])
                submitted = st.form_submit_button("Upload and validate", type="primary")
            if submitted:
                if file is None or not source.strip():
                    st.error("Choose a CSV file and enter a source system.")
                else:
                    payload = {
                        "name": file.name,
                        "sha256": __import__("hashlib")
                        .sha256(file.getvalue())
                        .hexdigest(),
                        "source": source.strip(),
                    }
                    key = stable_idempotency_key(
                        str(user.get("id", "")), "reviews-upload", payload
                    )
                    accepted = perform(
                        lambda: api.post_form(
                            "/api/v1/ingestions/reviews",
                            AcceptedJobDTO,
                            {"source_system": source.strip(), "idempotency_key": key},
                            {
                                "file": (
                                    file.name,
                                    file.getvalue(),
                                    file.type or "text/csv",
                                )
                            },
                        )
                    )
                    if accepted:
                        st.session_state["reviewiq_job_id"] = str(accepted.job_id)
                        st.success(
                            f"Upload accepted. Job {accepted.job_id} is {accepted.state}."
                        )
            job_id = st.session_state.get("reviewiq_job_id")
            if job_id:
                _job_panel(api, job_id, is_admin)
            if is_admin:
                st.markdown("### Recent jobs")
                jobs = perform(
                    lambda: api.get(
                        "/api/v1/jobs",
                        JobPageDTO,
                        {
                            "limit": 20,
                            "kind": "reviews_csv",
                            "cursor": page_cursor("review_jobs"),
                        },
                    )
                )
                if jobs and jobs.items:
                    st.dataframe(
                        [j.model_dump(mode="json") for j in jobs.items],
                        hide_index=True,
                        width="stretch",
                    )
                if jobs:
                    page_controls("review_jobs", jobs.next_cursor)
        with tab_review:
            chosen = (
                product_select(products, "Filter by product", key="review_product")
                if products
                else None
            )
            query = st.text_input("Review text contains")
            if st.button("Search reviews", type="primary"):
                st.session_state["reviewiq_review_search"] = {
                    "product_id": chosen,
                    "query": query or None,
                    "limit": 25,
                }
                st.session_state["reviewiq_review_records_cursor_stack"] = [None]
            params = st.session_state.get("reviewiq_review_search")
            if params:
                review_params = {**params, "cursor": page_cursor("review_records")}
                page = perform(
                    lambda: api.get("/api/v1/reviews", ReviewPageDTO, review_params)
                )
                if page:
                    if page.items:
                        st.dataframe(
                            [
                                {
                                    "Review ID": str(item.id),
                                    "Product ID": str(item.product_id),
                                    "Text": item.raw_text,
                                    "Enrichment": item.enrichment_status
                                    or "Not processed",
                                    "Overall sentiment": (item.prediction or {}).get(
                                        "resolved_label"
                                    )
                                    or "N/A",
                                    "Summary": (item.summary or {}).get("summary_text")
                                    or "—",
                                    "Aspects": ", ".join(
                                        a.get("aspect_key", "") for a in item.aspects
                                    ),
                                }
                                for item in page.items
                            ],
                            hide_index=True,
                            width="stretch",
                        )
                        if is_admin or user.get("role") == "analyst":
                            st.markdown("### Enrich a review")
                            with st.form("review_enrichment"):
                                selected_review = st.selectbox(
                                    "Review",
                                    page.items,
                                    format_func=lambda item: (
                                        f"{str(item.id)[:8]} · {item.raw_text[:90]}"
                                    ),
                                )
                                pipeline_version = st.text_input(
                                    "Pipeline version",
                                    value=DEFAULT_PIPELINE,
                                    help="A logical version label recorded with this result.",
                                )
                                force_new_version = st.checkbox(
                                    "Create a new result version",
                                    value=False,
                                    help="Use only when you intend to reprocess an already completed review.",
                                )
                                enrich_submitted = st.form_submit_button(
                                    "Queue enrichment", type="primary"
                                )
                            if enrich_submitted:
                                if not pipeline_version.strip():
                                    st.error("Enter a pipeline version.")
                                else:
                                    accepted = perform(
                                        lambda: api.post(
                                            f"/api/v1/reviews/{selected_review.id}/enrich",
                                            AcceptedJobDTO,
                                            {
                                                "pipeline_version": pipeline_version.strip(),
                                                "force_new_version": force_new_version,
                                            },
                                        )
                                    )
                                    if accepted:
                                        st.session_state[
                                            "reviewiq_enrichment_job_id"
                                        ] = str(accepted.job_id)
                                        st.success(
                                            f"Enrichment queued: {accepted.job_id} · {accepted.state}."
                                        )
                            enrichment_job_id = st.session_state.get(
                                "reviewiq_enrichment_job_id"
                            )
                            if enrichment_job_id:
                                st.button(
                                    "Refresh enrichment status",
                                    key="refresh_enrichment_status",
                                )
                                enrichment_job = perform(
                                    lambda: api.get(
                                        f"/api/v1/jobs/{enrichment_job_id}", JobDTO
                                    )
                                )
                                if enrichment_job:
                                    st.caption(
                                        f"Latest enrichment: {enrichment_job.state.title()} · "
                                        f"job {enrichment_job.id}"
                                    )
                                    if enrichment_job.state in {
                                        "queued",
                                        "running",
                                        "retry_wait",
                                    }:
                                        st.info("Enrichment is still processing.")
                                    elif enrichment_job.state == "failed":
                                        st.error("Enrichment failed.")
                                        if enrichment_job.last_error_code:
                                            st.caption(
                                                f"Error code: {enrichment_job.last_error_code}"
                                            )
                    else:
                        st.info("No reviews match these filters.")
                    st.caption(
                        "Stored source text and annotations are read from the backend; this page does not run inference."
                    )
                    page_controls("review_records", page.next_cursor)
