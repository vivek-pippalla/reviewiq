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
