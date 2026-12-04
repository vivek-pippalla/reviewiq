from __future__ import annotations

import streamlit as st

from frontend.api_client.schemas import AuditEventPageDTO, JobPageDTO, MonitorDTO
from frontend.components.common import page_controls, page_cursor, perform
from frontend.session import client


def render() -> None:
    st.title("Operations")
    st.write(
        "Admin view of job state, recent provider-call metrics and backend readiness."
    )
    with client() as api:
        health = perform(lambda: api.raw_get("/health/ready", authenticated=False))
        if health:
            if health.get("status") == "ok":
                st.success("Backend dependencies are ready.")
            else:
                st.warning("A backend dependency is unavailable.")
            st.json(health, expanded=False)
        metrics = perform(lambda: api.get("/api/v1/monitoring/summary", MonitorDTO))
        if metrics:
            st.subheader("Last 24 hours")
            calls = metrics.llm_calls
            columns = st.columns(4)
            columns[0].metric("Provider calls", calls.get("call_count", 0))
            columns[1].metric("Failed calls", calls.get("failed_calls", 0))
            columns[2].metric(
                "p50 latency (ms)",
                calls.get("p50_latency_ms")
                if calls.get("p50_latency_ms") is not None
                else "N/A",
            )
            columns[3].metric(
                "p95 latency (ms)",
                calls.get("p95_latency_ms")
                if calls.get("p95_latency_ms") is not None
                else "N/A",
            )
            st.caption(metrics.token_source)
            st.write("Job counts")
            st.dataframe(
                [
                    {"State": key, "Jobs": value}
                    for key, value in metrics.job_counts_by_state.items()
                ],
                hide_index=True,
                width="stretch",
            )
            st.write("Evaluation counts")
            st.dataframe(
                [
                    {"State": key, "Runs": value}
                    for key, value in metrics.evaluation_counts_by_state.items()
                ],
                hide_index=True,
                width="stretch",
            )
        jobs = perform(
            lambda: api.get(
                "/api/v1/jobs",
                JobPageDTO,
                {"limit": 50, "cursor": page_cursor("ops_jobs")},
            )
        )
        if jobs:
            st.subheader("Recent background jobs")
            if jobs.items:
                st.dataframe(
                    [job.model_dump(mode="json") for job in jobs.items],
                    hide_index=True,
                    width="stretch",
                )
            else:
                st.info("No background jobs are recorded.")
            page_controls("ops_jobs", jobs.next_cursor)
        st.subheader("Global audit timeline")
        st.caption(
            "Read-only audit events. Metadata is limited to safe operational identifiers."
        )
        with st.form("audit_filters"):
            filter_cols = st.columns(3)
            audit_action = filter_cols[0].text_input("Action filter")
            audit_entity = filter_cols[1].text_input("Resource type filter")
            audit_identity = filter_cols[2].text_input("Resource UUID filter")
            apply_audit_filters = st.form_submit_button("Apply filters")
        if apply_audit_filters:
            st.session_state["reviewiq_applied_audit_filters"] = {
                "action": audit_action.strip() or None,
                "entity_type": audit_entity.strip() or None,
                "entity_id": audit_identity.strip() or None,
            }
            st.session_state.pop("reviewiq_audit_events_cursor_stack", None)
        filters = st.session_state.get("reviewiq_applied_audit_filters", {})
        audit = perform(
            lambda: api.get(
                "/api/v1/audit/events",
                AuditEventPageDTO,
                {**filters, "limit": 50, "cursor": page_cursor("audit_events")},
            )
        )
        if audit:
            if audit.items:
                st.dataframe(
                    [
                        {
                            "Timestamp": event.occurred_at.isoformat(),
                            "Actor": event.actor or str(event.actor_id or "system"),
                            "Action": event.action,
                            "Resource": f"{event.entity_type} · {event.entity_id}",
                            "Request ID": event.request_id,
                            "Safe metadata": event.metadata,
                        }
                        for event in audit.items
                    ],
                    hide_index=True,
                    width="stretch",
                )
            else:
                st.info("No audit events match these filters.")
            page_controls("audit_events", audit.next_cursor)
