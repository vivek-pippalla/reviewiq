from __future__ import annotations

import streamlit as st

from frontend.api_client.schemas import (
    DocumentApprovalDTO,
    DocumentPageDTO,
    DocumentUploadDTO,
    JobDTO,
    KnowledgeAnswerDTO,
    ProductPageDTO,
)
from frontend.components.citations import citation_viewer
from frontend.components.common import page_controls, page_cursor, perform
from frontend.session import client


def render() -> None:
    st.title("Knowledge library")
    st.write(
        "Upload and approve document versions, then ask questions grounded in active sources."
    )
    with client() as api:
        user = st.session_state.get("reviewiq_user", {})
        is_admin = user.get("role") == "admin"
        products = perform(
            lambda: api.get("/api/v1/products", ProductPageDTO, {"limit": 100})
        )
        if products is None:
            return
        labels = {
            f"{p.name} · {p.external_product_id}": str(p.id) for p in products.items
        }
        browse, ask = st.tabs(["Documents", "Knowledge Q&A"])
        with browse:
            if is_admin:
                st.markdown("### Upload a new document version")
                with st.form("document_upload"):
                    logical_key = st.text_input("Logical document key")
                    category = st.selectbox(
                        "Category",
                        ["policy", "warranty", "troubleshooting", "faq", "manual"],
                    )
                    product_name = st.selectbox(
                        "Product scope", ["All products"] + list(labels)
                    )
                    file = st.file_uploader(
                        "PDF, DOCX or TXT", type=["pdf", "docx", "txt"]
                    )
                    submitted = st.form_submit_button("Upload document", type="primary")
                if submitted:
                    if not logical_key.strip() or file is None:
                        st.error("Provide a document key and choose a file.")
                    else:
                        data = {
                            "logical_document_key": logical_key.strip(),
                            "category": category,
                        }
                        if product_name != "All products":
                            data["product_id"] = labels[product_name]
                        uploaded = perform(
                            lambda: api.post_form(
                                "/api/v1/documents",
                                DocumentUploadDTO,
                                data,
                                {
                                    "file": (
                                        file.name,
                                        file.getvalue(),
                                        file.type or "application/octet-stream",
                                    )
                                },
                            )
                        )
                        if uploaded:
                            st.session_state["reviewiq_document_id"] = str(uploaded.id)
                            st.session_state["reviewiq_document_job_id"] = str(
                                uploaded.job_id
                            )
                            st.success(
                                f"Document version queued · {uploaded.status} · job {uploaded.job_id}"
                            )
            job_id = st.session_state.get("reviewiq_document_job_id")
            if job_id:
                st.button("Refresh document status", key="refresh_document_status")
                job = perform(lambda: api.get(f"/api/v1/jobs/{job_id}", JobDTO))
                if job:
                    st.write(
                        f"Latest document job · {job.state} · accepted {job.accepted_count if job.accepted_count is not None else 'pending'} · rejected {job.rejected_count if job.rejected_count is not None else 'pending'}"
                    )
            params: dict[str, str | int | None] = {
                "limit": 50,
                "cursor": page_cursor("documents"),
            }
            documents = perform(
                lambda: api.get("/api/v1/documents", DocumentPageDTO, params)
            )
            if documents:
                if not documents.items:
                    st.info("No visible document versions are available.")
                    page_controls("documents", documents.next_cursor)
                else:
                    st.dataframe(
                        [
                            {
                                "ID": str(doc.id),
                                "File": doc.filename,
                                "Version": doc.version,
                                "Category": doc.category,
                                "Status": doc.status,
                                "Approved": doc.is_approved,
                                "Expires": doc.expires_at.isoformat()
                                if doc.expires_at
                                else "No expiry recorded",
                            }
                            for doc in documents.items
                        ],
                        hide_index=True,
                        width="stretch",
                    )
                    page_controls("documents", documents.next_cursor)
                    if is_admin:
                        ready = [
                            doc
                            for doc in documents.items
                            if doc.status == "ready" and doc.retired_at is None
                        ]
                        if ready:
                            ids = {
                                f"{doc.filename} · v{doc.version} · {doc.id}": str(
                                    doc.id
                                )
                                for doc in ready
                            }
                            selected = st.selectbox(
                                "Document version to approve or revoke", list(ids)
                            )
                            decision = st.radio(
                                "Approval",
                                ["Approve", "Revoke approval"],
                                horizontal=True,
                            )
                            if st.button("Save approval", type="primary"):
                                result = perform(
                                    lambda: api.post(
                                        f"/api/v1/documents/{ids[selected]}/approve",
                                        DocumentApprovalDTO,
                                        {"approved": decision == "Approve"},
                                    )
                                )
                                if result:
                                    st.success(
                                        f"{result.status.title()} · approved={result.is_approved}"
                                    )
                                    st.rerun()
        with ask:
            with st.form("knowledge_question"):
                question = st.text_input(
                    "Question", placeholder="What does the warranty cover?"
                )
                product_name = st.selectbox(
                    "Product scope", ["All products"] + list(labels)
                )
                category = st.selectbox(
                    "Document category",
                    ["Any"]
                    + ["policy", "warranty", "troubleshooting", "faq", "manual"],
                )
                submitted = st.form_submit_button(
                    "Search approved knowledge", type="primary"
                )
            if submitted:
                if not question.strip():
                    st.error("Enter a question.")
                else:
                    body: dict[str, str] = {"question": question.strip()}
                    if product_name != "All products":
                        body["product_id"] = labels[product_name]
                    if category != "Any":
                        body["category"] = category
                    answer = perform(
                        lambda: api.post(
                            "/api/v1/knowledge/ask", KnowledgeAnswerDTO, body
                        )
                    )
                    if answer:
                        if answer.status == "answered":
                            st.success("Answer found in approved source material.")
                            st.write(answer.answer)
                        elif answer.status == "insufficient_evidence":
                            st.info(
                                "The approved sources do not support an answer to this question."
                            )
                        else:
                            st.warning(
                                "The knowledge service returned an unavailable status."
                            )
                        citation_viewer(answer.citations)
                        if answer.limitations:
                            with st.expander("Source limitations"):
                                for item in answer.limitations:
                                    st.write("• " + item)
                        st.caption(f"Retrieval run: {answer.retrieval_run_id}")
