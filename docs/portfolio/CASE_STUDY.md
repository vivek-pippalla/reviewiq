# ReviewIQ case study

ReviewIQ brings **Customer Review Intelligence** and support operations together in a local portfolio demo. An analyst investigates review themes and opens their original evidence. A support agent drafts against approved policy and records a decision on the exact revision. Both journeys use synthetic data.

The core challenge was deciding what each layer should be trusted to do. PostgreSQL computes aggregates and enforces durable relationships. Scoped vector and text retrieval find candidates for explanation. Local Qwen selects excerpts or drafts within validated evidence constraints, and human review owns support decisions. FastAPI enforces access and workflow contracts while Streamlit handles presentation.

Two design choices made this practical to operate. A durable PostgreSQL job ledger complements Redis/RQ delivery, preserving retry, provenance and row outcomes for long-running work. A coordinated recovery unit pairs a PostgreSQL dump with checksummed uploads, so the restored database can still resolve the sources it cites. See the [architecture](../architecture/ARCHITECTURE.md) and [release evidence](../reports/RELEASE_REVIEW.md).

The verified release included 134 distinct backend tests across the main run and focused reruns, 18 frontend tests, and offline CPU MiniLM, DeBERTa and BiLSTM inference. One frozen synthetic baseline passed 48/48 checks. Final recovery comparisons covered 22 public tables and validated file hashes and vector indexes. The published source release passed [GitHub Actions run 13](https://github.com/vivek-pippalla/reviewiq/actions/runs/47772819436). [Test evidence](../reports/TEST_REPORT.md) · [Phase 8 baseline](../reports/PHASE8_BASELINE.md)

The release is scoped to local synthetic demonstration with documented residual security risks. Independent reproduction and model-quality assessment remain pending. See the [interview demo](../learning/10_INTERVIEW_DEMO.md) for a replay outline.
