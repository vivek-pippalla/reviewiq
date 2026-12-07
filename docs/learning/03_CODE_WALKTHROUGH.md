# Follow the code

Use this as a reading order, with each arrow representing a workflow stage. For each stage identify a caller, input, state written and failure response.

| Journey | Source anchors | Predict before reading |
| --- | --- | --- |
| Sign in and open a page | [session.py](../../frontend/session.py) → [client.py](../../frontend/api_client/client.py) → [main.py](../../backend/app/main.py), [routes.py](../../backend/app/routes.py), [security.py](../../backend/app/security.py) | Which object holds the token and where does the current role come from? |
| Import | [ingestion_api.py](../../backend/app/ingestion_api.py), [ingestion_csv.py](../../backend/app/ingestion_csv.py), [ingestion_storage.py](../../backend/app/ingestion_storage.py), [ingestion_repo.py](../../backend/app/ingestion_repo.py) → [dispatch](../../backend/app/ingestion_dispatch.py), [worker logic](../../backend/app/ingestion_work.py) | What is rejected at upload time versus recorded as a row outcome? |
| Enrich then index | [enrichment_api.py](../../backend/app/enrichment_api.py) → `process_enrichment`, `finalize` in [enrichment.py](../../backend/app/enrichment.py) → `queue_review_index`, `index_reviews` in [review_retrieval.py](../../backend/app/review_retrieval.py) | What can exist in SQL before it appears in qualitative retrieval? |
| Ask about reviews | [intelligence page](../../frontend/pages/intelligence.py) → `route`, `ask`, `explain` in [intelligence.py](../../backend/app/intelligence.py), [analytics.py](../../backend/app/analytics.py), [review_evidence.py](../../backend/app/review_evidence.py) | Which code owns numbers and which is allowed to select text? |
| Publish a knowledge version | [document_api.py](../../backend/app/document_api.py) → [extract](../../backend/app/document_extract.py), [chunk](../../backend/app/document_chunks.py), [worker](../../backend/app/document_work.py) → [knowledge.py](../../backend/app/knowledge.py) | Why does successful extraction differ from approval? |
| Decide on a reply | [tickets page](../../frontend/pages/tickets.py) → `prepare`, `generate`, `draft`, `current`, `edit`, `decide` in [support.py](../../backend/app/support.py) | Which revision can be acted on after an edit? |
| Inspect evidence quality | [evaluation_api.py](../../backend/app/evaluation_api.py), [evaluation_work.py](../../backend/app/evaluation_work.py), [evaluation.py](../../backend/app/evaluation.py), [llm_trace.py](../../backend/app/llm_trace.py), [audit_api.py](../../backend/app/audit_api.py) | Which rows explain execution and which describe actor actions? |

**Interview question:** Why trace by workflow instead of following the UI file alone? Ownership crosses HTTP, transactions and a queue. The UI can say a job was accepted while the database still records queued work. A synchronous monolith shortens the trace, but couples request latency to extraction and inference.

## Execution trace: one review

Representative fields below illustrate contracts, not captured execution results. Start with CSV identity `external_review_id=R1`, a known product, text and rating. In [ingestion_api.py](../../backend/app/ingestion_api.py), `reviews_csv` delegates to `upload`: validate structure, hash/persist bytes, create the durable ledger and return an accepted job identity. A malformed file fails before queueing; row-level errors are recorded later. `dispatch` attempts queue delivery after durable acceptance, so broker failure does not mean accepted data disappeared.

[ingestion_work.process](../../backend/app/ingestion_work.py) checks the current lease token, reads checksum-verified bytes, normalizes rows and calls `ingestion_repo.persist_row`. Each batch transaction commits source records, row outcomes and counters together. A replay is distinguished from a conflicting identity; source text is not overwritten. Inspect `test_phase3.py` for ingestion contracts.

Enrichment is a separate request: [enrichment.request_enrichment](../../backend/app/enrichment.py) creates work; `process_enrichment`, `execute_component`, `validate_component` and `finalize` coordinate ABSA, summary and sentiment, validate outputs and persist versioned results with model-run lineage. Provider attempts are not a database transaction spanning a network call. Lease renewal and guarded finalization protect publication. A review can persist even when enrichment is unavailable. Inspect `test_phase4c.py`.

[review_retrieval.queue_review_index](../../backend/app/review_retrieval.py) queues explicit indexing; `index_reviews` writes the derived search representation and commits the batch. It can index raw reviews before enrichment. [analytics.metrics](../../backend/app/analytics.py) selects the requested pipeline's latest result and computes fixed SQL aggregates. [intelligence.ask](../../backend/app/intelligence.py) routes the question; `explain` selects prepared evidence. Numeric results survive generation failure. Follow `review_evidence.py` for product/version/aspect validation; inspect `test_phase6.py`. A useful trace records review ID, pipeline/result version, retrieval-run ID and model-run ID, rather than assuming every stage is one operation.

## Execution trace: policy to decision

[document_api.upload_document](../../backend/app/document_api.py) stores a versioned source and durable work. [document_work.run_document](../../backend/app/document_work.py) extracts supported bytes, calls `document_chunks.chunk_document`, embeds slices and publishes document/chunk state under the job claim. Index success and administrator approval are separate. `approve_document` requires a ready version. Failed extraction must not expose a ready approved document. Inspect `test_phase5_integration.py`.

For a support ticket, [support.classify](../../backend/app/support.py) applies `classify_ticket` and order matching. `draft` reserves the ticket version, `prepare` filters approved applicable passages, and `generate` asks Qwen for bounded selections. Missing guidance/order evidence can force manual handling. Generated output becomes a persisted action with retrieval/model references; it is not sent externally.

`edit` requires the current action/revision and exact sourced passages, then creates a child and supersedes its parent. `decide` rechecks current revision and approval applicability, persists the decision/text hash and transitions ticket state with audit in one transaction. `history` exposes chronological records. Inspect `test_phase7.py` for stale decisions, concurrent actions, source revocation and edit restrictions. The key design choice is keeping human authority and durable evidence outside generation.

Reading exercise: trace one successful row and one rejected row in the same import. Expected: original accepted data survives; the ledger records both outcomes and a partial terminal state. Then revoke a document before approval of a draft: the decision must recheck applicability, not trust the old generation-time retrieval.
