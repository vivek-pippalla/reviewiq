# Phase 7 support workflow

The support API reuses Phase 3 ticket intake and Phase 5 document retrieval. Support and admin roles share the single demo organization's ticket queue. Every decision uses the authenticated actor and the current revision.

## API and review flow

- POST /api/v1/tickets accepts the existing intake payload and idempotency key.
- GET /api/v1/tickets lists bounded, filtered tickets. GET /api/v1/tickets/{id} includes chronological actions, immutable decisions and audit events.
- POST /api/v1/tickets/{id}/classify records support-rules-1 classification and resolves an unambiguous product-matching synthetic order.
- GET /api/v1/tickets/{id}/order returns matched, unknown or product_mismatch. Eligibility always requires human review.
- POST /api/v1/tickets/{id}/drafts takes ticket_version. It reserves the ticket, retrieves current approved evidence, calls Qwen once and validates the selected passages. Concurrent or stale requests return 409.
- PATCH /api/v1/tickets/{id}/drafts/{action_id} takes expected_revision and text. Edits retain the complete sourced passages. Operators can reorder passages or choose either supported acknowledgment and closing from the OpenAPI implementation constants. An unsupported edit returns 422. Each edit creates a linked child and supersedes its undecided parent.
- POST /api/v1/tickets/{id}/drafts/{action_id}/decision takes expected_revision, approve or reject, and a mandatory reason for rejection. It rechecks approved-source applicability on approval, records the exact text hash and actor, and closes the action atomically.
- An exact repeat with the same Idempotency-Key, actor, revision, decision and reason returns the recorded decision. Conflicting or ordinary duplicate decisions return 409.

The UI should display the full draft, policy excerpts, citation references, issue_category and safety_flags before offering approve or reject. Display the exact action revision being decided. Approved is an internal state. The history exposes model-run and retrieval-run IDs for provenance. The response's id and action_id identify the same action.

## Evidence and limitations

Qwen2.5:3b chooses permitted acknowledgment/closing text and complete passages from prepared evidence. Python determines the source references, roles, product scope, policy categories, date validity, order matching and workflow transitions. Each returned source supports an exact passage in the draft. Retrieval membership alone does not establish relevance. Deterministic keyword rules provide a conservative relevance filter, while the operator reviews applicability.

Warranty requests require a warranty passage and a unique delivered order whose product and warranty dates match. Other return requests also require a unique matching delivered order. The service never declares a refund entitlement or executes an order change. Complex policy exceptions and unconstrained human rewriting remain outside this conservative draft contract.

Draft reservations older than 180 seconds can be retried using the current ticket_version. A version fence prevents an older invocation from overwriting a newer attempt. An interrupted process can leave its model-run trace started, indicating an unknown provider outcome. A normal timeout records timeout and leaves the ticket needing manual handling.

The supported taxonomy is battery, connectivity, delivery, returns and other. Missing or unsuitable evidence produces 424 and needs_manual_handling. Unknown classifications normally require manual handling. Approved document selection has bounds of ten retrieval candidates and 1,200 characters per passage. This deliberately restricts broad or lengthy policy documents.

## Synthetic order seed

From backend, use the configured disposable/demo database and run:

    python -m scripts.seed_mock_orders --product-id UUID --reference DEMO-ORDER-1 --purchase-date 2026-12-01 --warranty-end 2027-12-01

The seed only inserts synthetic orders and refuses an existing reference. The application exposes read-only lookup. Database triggers reject order updates and deletion.

## Migration and validation

0006_support branches from 0004_documents and can be installed independently of Phase 6. 0007_phase_merge joins the independent support and review-index branches for normal head upgrades. Existing non-null ticket mock_order_id values must resolve to seeded orders before the FK can be installed. Migration fails rather than discarding such values.

The bounded live verification used real PostgreSQL/pgvector, pinned local MiniLM and three real qwen2.5:3b calls through authenticated FastAPI TestClient requests. Test-driven human-decision requests exercised edit/approve and reject/regenerate/approve. The live artifact is docs/reports/phase7/live_workflow.json. Developer acceptance of the demonstrated human-review workflow remains pending.
