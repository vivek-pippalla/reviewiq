from __future__ import annotations

import streamlit as st

from frontend.api_client.schemas import (
    DecisionDTO,
    ProductPageDTO,
    SupportActionDTO,
    TicketCreatedDTO,
    TicketDetailDTO,
    TicketPageDTO,
    current_revision,
)
from frontend.components.citations import citation_viewer
from frontend.components.common import (
    page_controls,
    page_cursor,
    perform,
    stable_idempotency_key,
)
from frontend.session import client


def _ticket_detail(api, ticket_id: str) -> None:
    detail = perform(lambda: api.get(f"/api/v1/tickets/{ticket_id}", TicketDetailDTO))
    if detail is None:
        return
    st.markdown(f"### Ticket · {detail.status.replace('_', ' ').title()}")
    st.write(detail.raw_text)
    st.caption(
        f"Category: {detail.issue_category or 'Not classified'} · version {detail.version} · order {detail.order_reference or 'not supplied'}"
    )
    if detail.status == "open" and st.button(
        "Classify ticket and retrieve policy context",
        type="primary",
        key="classify_ticket",
    ):
        classified = perform(
            lambda: api.post_raw(f"/api/v1/tickets/{ticket_id}/classify")
        )
        if classified:
            st.success(
                f"Ticket classified as {classified.get('issue_category') or 'unresolved'}."
            )
            st.rerun()
    if detail.status in {"classified", "rejected", "needs_manual_handling"}:
        with st.form("generate_draft"):
            st.info(
                "Draft generation uses active policy sources and the current ticket version."
            )
            generate = st.form_submit_button(
                "Generate a grounded draft", type="primary"
            )
        if generate:
            result = perform(
                lambda: api.post(
                    f"/api/v1/tickets/{ticket_id}/drafts",
                    SupportActionDTO,
                    {"ticket_version": detail.version},
                )
            )
            if result:
                st.success(
                    f"Revision {result.revision} created. Review the full text and sources below."
                )
                st.rerun()
    if detail.actions:
        st.markdown("### Draft revisions")
        for action in detail.actions:
            with st.expander(
                f"Revision {action.revision} · {action.status.replace('_', ' ').title()}",
                expanded=action.status == "awaiting_approval",
            ):
                st.markdown("**Exact draft text**")
                st.text(action.text)
                if action.citations:
                    citation_viewer(action.citations)
                if current_revision(detail.status, detail.actions, action):
                    with st.form(f"edit_revision_{action.revision}"):
                        edited = st.text_area(
                            "Edit wording", value=action.text, height=220
                        )
                        st.caption(
                            "Keep every retrieved source passage and its whitespace unchanged. "
                            "Allowed openings are ‘Thank you for letting us know.’ and ‘I understand your concern.’ "
                            "Allowed closings are ‘Could you share what you have already tried?’ and "
                            "‘Could you confirm the details for a support agent to review?’"
                        )
                        confirmed_edit = st.checkbox(
                            "Save this exact text as a new revision",
                            key=f"confirm_edit_{action.revision}",
                        )
                        save_edit = st.form_submit_button("Save edited revision")
                    if save_edit:
                        if not confirmed_edit:
                            st.error("Confirm the exact edited text before saving.")
                        else:
                            child = perform(
                                lambda: api.patch(
                                    f"/api/v1/tickets/{ticket_id}/drafts/{action.id}",
                                    SupportActionDTO,
                                    {
                                        "expected_revision": action.revision,
                                        "text": edited,
                                    },
                                )
                            )
                            if child:
                                st.success(
                                    f"Saved as revision {child.revision}; the previous revision remains in history."
                                )
                                st.rerun()
                    approve_tab, reject_tab = st.tabs(["Approve", "Reject"])
                    with approve_tab:
                        st.warning(
                            "Approval records the hash of the exact draft text shown above. No message is sent to a customer."
                        )
                        with st.form(f"approve_revision_{action.revision}"):
                            approve_confirm = st.checkbox(
                                "I reviewed and approve this exact text",
                                key=f"confirm_approve_{action.revision}",
                            )
                            approved = st.form_submit_button(
                                "Confirm approval", type="primary"
                            )
                        if approved:
                            if not approve_confirm:
                                st.error(
                                    "Confirm that you reviewed the exact draft text."
                                )
                            else:
                                key = stable_idempotency_key(
                                    str(detail.id),
                                    "decision",
                                    [action.id, action.revision, "approve", None],
                                )
                                decision = perform(
                                    lambda: api.post(
                                        f"/api/v1/tickets/{ticket_id}/drafts/{action.id}/decision",
                                        DecisionDTO,
                                        {
                                            "expected_revision": action.revision,
                                            "decision": "approve",
                                        },
                                        headers={"Idempotency-Key": key},
                                    )
                                )
                                if decision:
                                    st.success(
                                        f"Revision {decision.revision} approved and recorded."
                                    )
                                    st.rerun()
                    with reject_tab:
                        with st.form(f"reject_revision_{action.revision}"):
                            reason = st.text_area(
                                "Reason for rejection", max_chars=1000
                            )
                            reject_confirm = st.checkbox(
                                "Reject this exact revision and preserve it in history",
                                key=f"confirm_reject_{action.revision}",
                            )
                            rejected = st.form_submit_button("Confirm rejection")
                        if rejected:
                            if not reject_confirm or not reason.strip():
                                st.error(
                                    "Confirm the action and provide a rejection reason."
                                )
                            else:
                                clean_reason = reason.strip()
                                key = stable_idempotency_key(
                                    str(detail.id),
                                    "decision",
                                    [
                                        action.id,
                                        action.revision,
                                        "reject",
                                        clean_reason,
                                    ],
                                )
                                decision = perform(
                                    lambda: api.post(
                                        f"/api/v1/tickets/{ticket_id}/drafts/{action.id}/decision",
                                        DecisionDTO,
                                        {
                                            "expected_revision": action.revision,
                                            "decision": "reject",
                                            "reason": clean_reason,
                                        },
                                        headers={"Idempotency-Key": key},
                                    )
                                )
                                if decision:
                                    st.success(
                                        f"Revision {decision.revision} rejected. Its text and citations remain unchanged."
                                    )
                                    st.rerun()
    if detail.events:
        st.markdown("### Ticket audit timeline")
        st.dataframe(detail.events, hide_index=True, width="stretch")
    if detail.decisions:
        st.markdown("### Approval decisions")
        st.dataframe(detail.decisions, hide_index=True, width="stretch")


def render() -> None:
    st.title("Support tickets")
    st.write(
        "Classify a ticket, inspect policy evidence, and manage exact-text draft revisions."
    )
    with client() as api:
        products = perform(
            lambda: api.get("/api/v1/products", ProductPageDTO, {"limit": 100})
        )
        if products is None:
            return
        labels = {
            f"{p.name} · {p.external_product_id}": str(p.id) for p in products.items
        }
        create, browse = st.tabs(["New ticket", "Ticket history"])
        with create:
            with st.form("create_ticket"):
                selected = st.selectbox(
                    "Product", list(labels) if labels else ["No products"]
                )
                text = st.text_area(
                    "Customer's original message", max_chars=20000, height=150
                )
                order = st.text_input("Synthetic order reference (optional)")
                external = st.text_input("External ticket ID (optional)")
                submitted = st.form_submit_button(
                    "Create ticket", type="primary", disabled=not labels
                )
            if submitted:
                if not text.strip():
                    st.error("Enter the customer's message.")
                else:
                    body = {
                        "product_id": labels[selected],
                        "ticket_text": text,
                        "mock_order_reference": order.strip() or None,
                        "external_ticket_id": external.strip() or None,
                    }
                    user = st.session_state.get("reviewiq_user", {})
                    key = stable_idempotency_key(
                        str(user.get("id", "")), "ticket-create", body
                    )
                    result = perform(
                        lambda: api.post(
                            "/api/v1/tickets",
                            TicketCreatedDTO,
                            body,
                            headers={"Idempotency-Key": key},
                        )
                    )
                    if result:
                        st.session_state["reviewiq_ticket_id"] = str(result.id)
                        st.success(f"Ticket created · {result.id} · {result.status}")
        with browse:
            page = perform(
                lambda: api.get(
                    "/api/v1/tickets",
                    TicketPageDTO,
                    {"limit": 50, "cursor": page_cursor("tickets")},
                )
            )
            ids: dict[str, str] = {}
            if page and page.items:
                ids = {
                    f"{item.id} · {item.issue_category or 'unclassified'} · {item.status}": str(
                        item.id
                    )
                    for item in page.items
                }
                st.dataframe(
                    [item.model_dump(mode="json") for item in page.items],
                    hide_index=True,
                    width="stretch",
                )
            elif page:
                st.info("No tickets are available yet.")
            if page:
                page_controls("tickets", page.next_cursor)
            current_id = st.session_state.get("reviewiq_ticket_id")
            if ids:
                selected = st.selectbox(
                    "Open ticket",
                    list(ids),
                    index=next(
                        (
                            i
                            for i, value in enumerate(ids.values())
                            if value == current_id
                        ),
                        0,
                    ),
                )
                current_id = ids[selected]
            if current_id:
                _ticket_detail(api, current_id)
