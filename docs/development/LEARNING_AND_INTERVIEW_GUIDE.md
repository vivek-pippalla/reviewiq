# ReviewIQ learning and interview handbook

Study baseline: release commit [33b28f8](https://github.com/vivek-pippalla/reviewiq/commit/33b28f80e1823890d977258cc88b0445e7b3b48d), [CI run 13](https://github.com/vivek-pippalla/reviewiq/actions/runs/47772819436). This guide supplements, not replaces, the architecture, API, model and operator documentation. Read the implementation and explain it in your own words. All quality claims are bounded to the documented local synthetic demonstration.

## 1. Explain the project in 60 seconds

ReviewIQ is a local-first Customer Review Intelligence and support operations copilot. It imports customer reviews, extracts sentiment and aspects, and enables analysts to ask bounded questions about products. Numeric questions use SQL; qualitative questions retrieve review evidence and use a local language model to produce a cited explanation. Support agents retrieve approved policy passages, generate a draft and explicitly approve or reject a revision. FastAPI owns business logic, Streamlit is a thin client, PostgreSQL stores durable state, Redis/RQ handles background jobs, and Ollama runs on the host. The system was tested on a CPU-only workstation. It is a portfolio demonstration, not an autonomous support agent or production service.

## 2. System mental model

Browser → Streamlit → FastAPI → PostgreSQL/pgvector. FastAPI dispatches jobs through Redis → RQ worker. API and worker access private upload storage, read-only local model assets and host Ollama. Five Compose services: frontend, API, worker, PostgreSQL, Redis; Ollama is external to Compose.

| Technology | What to learn | Why it is here / trade-off |
|---|---|---|
| FastAPI / Pydantic | HTTP, schemas, dependency injection, validation | Typed API boundary; more explicit separation than UI-only app |
| Streamlit | Session state, reruns, forms | Rapid Python UI; less layout control than a custom frontend |
| SQLAlchemy / Alembic | Sessions, transactions, migrations | Durable schema evolution; migration discipline required |
| PostgreSQL | joins, constraints, transactions, aggregates | One authoritative relational store |
| pgvector / FTS | cosine similarity, lexical matching, ranking | Keep search beside relational filters; not a separate vector service |
| Redis / RQ | queues, workers, retries | Keep long work outside HTTP requests; delivery is not durable business truth |
| Ollama | local inference, quantization, timeouts | No hosted generation dependency; CPU latency and memory constraints |
| Docker Compose | images, containers, volumes, networking | Repeatable local topology; assets still need provisioning |

Read [architecture](../architecture/ARCHITECTURE.md), [decisions](../architecture/ARCHITECTURE_DECISIONS.md), [API](../architecture/API.md), [database](../architecture/DATABASE.md).

## 3. Walk the code, not just the diagrams

Open these paths under backend/app in this order. Function names below are navigation anchors, not a claim that every call is direct.

| Workflow | Files and anchors | Explain aloud |
|---|---|---|
| Startup and access | main.py, settings.py, security.py, db.py | Where configuration, authentication and database sessions live |
| Import | ingestion_api.py, ingestion_csv.py, ingestion_storage.py, ingestion_repo.py, ingestion_dispatch.py, ingestion_work.py | Validation, checksum, job ledger, row outcomes, retry |
| Enrichment | enrichment.py: request_enrichment, process_enrichment, execute_component, finalize; sentiment.py | How component outputs and provenance are persisted |
| Analytics | analytics.py; intelligence.py: route, render, ask | Why counts use SQL rather than LLM arithmetic |
| Review search | embeddings.py; review_retrieval.py: index_reviews, retrieve_reviews; review_evidence.py | Scope, indexing, evidence and citation |
| Document search | document_api.py, document_extract.py, document_chunks.py, document_work.py, knowledge.py | Upload, extract, chunk, embed, approve, retrieve |
| Support | support.py: classify_ticket, prepare, generate, draft, edit, decide, current | Classification, order guard, revision, human decision |
| Evaluation | evaluation.py, evaluation_work.py, evaluation_api.py, llm_trace.py, audit_api.py | Frozen fixtures, metrics, trace versus audit |

For each file, locate one caller, one input, one output, one failure path and one relevant test. Draw the sequence from memory before looking at the architecture diagram.

## 4. NLP and ML foundations

**Overall sentiment versus ABSA.** Overall sentiment labels the review as a whole; aspect-based sentiment identifies a target and its polarity. “Great sound, terrible battery” contains positive sound and negative battery evidence. The legacy BiLSTM provides binary sentiment; the separate mixed resolver uses ABSA evidence balance (minority polar evidence share at least 0.35). This is a heuristic, not a calibrated probability.

**BiLSTM.** An LSTM uses gates to retain or discard sequence information; bidirectionality reads both directions. The documented legacy pipeline uses a paired tokenizer and model, 320-token padded input and a 0.5 binary threshold. Understand vocabulary, OOV, padding, embeddings, sigmoid and binary cross-entropy as concepts; do not invent the historical training split or accuracy.

**Transformer.** Self-attention contextualizes tokens using query/key/value projections; attention weights are computed from scaled dot products and softmax. DeBERTa is an encoder used for aspect-conditioned sentiment; Qwen is a generative model. MiniLM produces sentence embeddings for retrieval. These roles are different and not interchangeable.

**Actual model choices.** Qwen3.5 2B via Ollama is primary ABSA and summarization; spaCy + DeBERTa is traditional ABSA fallback. Short summaries pass through (at most 15 words); failed long summaries preserve source text and attempted-provider provenance. FLAN-T5-small and the optional fine-tuned checkpoint are disabled as automatic release fallback. Qwen2.5 3B serves review explanations and support drafts. MiniLM uses 384-dimensional vectors. Read [model card](../ai/MODEL_CARD.md) and [data card](../ai/DATA_CARD.md). Do not say the release uses the fine-tuned summarizer.

**Practice:** take three synthetic reviews, annotate aspect/polarity manually, predict where a binary classifier and ABSA disagree, and explain why an independent labeled test set is necessary.

## 5. RAG and grounded answers

RAG retrieves relevant evidence before generation; it does not retrain the LLM. Embeddings encode semantic similarity; cosine similarity is dot(a,b)/(norm(a) norm(b)). FTS uses lexical matching and language processing. ReviewIQ combines lexical and vector hits with a deterministic deduplicated union, not an invented learned reranker. Filters constrain product/date/pipeline/aspect or approved document scope before evidence is used.

Review import, enrichment and indexing are separate actions. A review may exist in SQL but not yet be available for qualitative search. Document retrieval filters approved/current versions, effective dates, scope and category. Citation checks constrain returned evidence identifiers; they do not prove semantic truth. Insufficient evidence or invalid provider output can lead to abstention/manual handling. SQL counts have typed denominators and parameterized queries; the LLM is not allowed to invent aggregate counts.

Read [retrieval benchmark](../development/PHASE6_RETRIEVAL_BENCHMARK.md). Recall@5 measures retrieved relevant items relative to all relevant items; MRR@10 averages reciprocal rank of the first relevant hit (zero if absent). Four queries over ten reviews yielded mean 1.00/1.00 for vector and union and 0.25/0.25 for FTS. This tiny synthetic benchmark does not establish general superiority.

## 6. Backend, data and reliability

PostgreSQL owns job status and retries; Redis is delivery infrastructure. Source identity and checksums distinguish replay, duplicate and conflict. Ingestion commits batches of 50 with outcomes and counters. Database leases and generation checks protect against stale workers; retries have bounded budgets. Explain why a queue alone does not provide exactly-once business effects.

Core relationships: product → reviews → predictions/summaries/aspects → aspect evidence; review → search index; document → chunks; ticket → support actions → approvals; jobs → records/model runs/evaluation runs. Alembic head is 0009_review_index_jobs. Audit events are append-only by database contract. Product writes and audit events share a transaction.

JWT authenticates requests; API resolves current active role from DB. Argon2id hashes passwords; Redis throttles login. Admin, analyst and support have distinct permissions. UI hiding is not authorization. Local sign-out clears browser session token, not server-side revocation. Default token lifetime is 15 minutes. Database and Redis have no published release ports. Read API and database docs for exact contracts.

Support decisions target a specific revision; edits preserve exact evidence passages, regeneration links prior actions, and order guards can force manual handling. No outbound sending, refund or order mutation integration.

## 7. Testing, deployment and honest results

- 134 backend tests passed across main run and focused reruns; 18 frontend tests passed; static checks passed.
- 48/48 frozen synthetic regression checks; separate deliberate failure demo is not part of that baseline.
- Five services healthy, offline MiniLM/DeBERTa/BiLSTM inference verified; historical release CI run 13 passed; documentation commit 56fabbdb87f58ac57756b78322de92d3c57182c0 subsequently passed [run 15](https://github.com/vivek-pippalla/reviewiq/actions/runs/47776763131).
- Two isolated restores verified database and private files. Stop writers, capture database and file inventory/checksums, restore to distinct volumes, refuse existing destination.
- Security scan raw matches reduced from 477 high/36 critical to 325 high/9 critical. Residual risks explicitly accepted only for local synthetic use. Python audit scope excludes exact CPU wheel binary assurance.
- Independent human model quality, second-operator reproduction and external artifact redistribution remain unverified.

Read [test report](../reports/TEST_REPORT.md), [release review](../reports/RELEASE_REVIEW.md), [baseline](../reports/PHASE8_BASELINE.md), [startup](../development/LOCAL_STARTUP.md). Historical report statements about pre-commit CI and licensing are superseded by the release commit and successful run above; do not mistake them for current repository status.

## 8. Interview questions and answer checkpoints

Answer first without reading the checkpoint.

| Question | Answer checkpoint |
|---|---|
| What problem did you solve? | Two journeys, evidence and human decisions |
| Why local-first? | CPU constraints, local control, latency trade-off |
| Why FastAPI plus Streamlit? | Typed service boundary, thin UI |
| Why PostgreSQL instead of separate vector DB? | Relational scope plus pgvector/FTS, fewer services |
| Why Redis if PostgreSQL stores jobs? | Delivery versus durable state |
| What happens on duplicate upload? | Source identity/checksum, row outcomes, no source mutation |
| What if a worker crashes? | Leases, bounded retry, stale-generation protection |
| Why separate ABSA and overall sentiment? | Aspect polarity versus whole-review label |
| Why BiLSTM and transformer together? | Different roles, legacy baseline, explicit provenance |
| What is self-attention? | Q/K/V, contextual token representation |
| Why use MiniLM? | Compact 384-dimensional semantic representation |
| What is hybrid RAG? | Lexical + vector union, scope, citations |
| Why not let LLM generate SQL? | Bounded intents, deterministic counts, safer contracts |
| Can citations eliminate hallucinations? | No; validate identifiers, still need semantic assessment |
| What happens without evidence? | Abstention or manual handling |
| How do you prevent stale approval? | Decision tied to current revision |
| What is the difference between trace and audit? | Model/retrieval execution versus actor/action history |
| How did you measure quality? | Synthetic contracts and small retrieval benchmark; human quality pending |
| Is it production-ready? | No, local synthetic conditional scope |
| What was the hardest problem? | Choose a real example below and explain your own debugging steps |
| Did you train all models? | No; integrated pretrained and legacy assets; optional fine-tuning is not release runtime |
| How did you use AI coding tools? | Describe actual planning, implementation assistance, review and manual verification honestly |
| What would you improve next? | Independent labels, broader evaluation, security before hosting |

## 9. Engineering stories to rehearse

Use situation → task → action → result. These are documented examples, not a script claiming personal actions you did not take.

- Retrieval: explain the small benchmark, exact aspect scope and why SQL and qualitative routes differ.
- Model failure: explain fallback provenance, source preservation and abstention rather than pretending every call succeeds.
- Release: explain compatible dependency updates, preserved CPU inference and explicitly accepted residual risks.
- Recovery: explain isolated restores, writer control, checksums and refusal of existing volumes.

## 10. Seven-day study plan (60–90 minutes per day)

| Day | Study | Active recall deliverable |
|---|---|---|
| 1 | README, architecture, two journeys | Draw system and give 60-second pitch |
| 2 | API, DB, authentication, ingestion | Trace one CSV row and explain retries |
| 3 | NLP, model/data cards | Explain BiLSTM, ABSA, attention and model roles |
| 4 | Embeddings, retrieval, intelligence | Explain cosine, FTS, Recall/MRR; trace one citation |
| 5 | Documents, support, audit | Trace approved policy to revision and decision |
| 6 | Evaluation, Docker, recovery, security | Explain test evidence and limits; rehearse failure story |
| 7 | Demo and mock interview | Deliver five-minute demo and answer questions without notes |

## 11. Five-minute demo

Follow [demo guide](../../frontend/DEMO_GUIDE.md). Prepare the synthetic accounts and assets before interview. 0:00–0:45 problem and architecture; 0:45–2:00 review import/enrichment/index and SQL versus cited answer; 2:00–3:30 approved policy and support revision; 3:30–4:15 audit and evaluation; 4:15–5:00 deployment, limitations and lessons. Use screenshots or recording if CPU inference is slow. Never show passwords or tokens.

Readiness check: can you draw the architecture, trace both journeys in code, explain every model role, justify the database/queue split, calculate a simple cosine similarity and MRR, describe a failure and recovery, and state limitations without notes? If not, revisit only the weak topic. No additional application development is required.
