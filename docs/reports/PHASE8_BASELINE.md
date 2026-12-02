# Phase 8 baseline report

**Date:** 2026-12-02  
**Suite:** `core_regression_v1` `1.0.0`  
**Status:** One complete PostgreSQL/Redis shared-ledger evaluation succeeded.

An authenticated API submission created a linked evaluation run and `kind=evaluation` job. Redis queued the job and an RQ `SimpleWorker` consumed it. The worker persisted a successful run with **48/48 deterministic checks passed**, zero failed cases, metrics, environment and hashes. The test fixture verified the linked ledger rows and then dropped its uniquely named disposable database.

- Job ID: `99b6970a-c814-4dd2-8e1f-a12f777e2061`
- Evaluation run ID: `24caf15a-6630-4139-a740-f5e2c10f4d34`
- Environment: Python 3.11.14; PostgreSQL 16.10; Redis; RQ 2.3.3.

## Measured fixture results

| Area | Cases | Measured result | Provenance and limit |
| --- | ---: | --- | --- |
| Ticket classification | 9 | 9/9, accuracy 1.00 | Synthetic expected labels; not human-adjudicated |
| Policy applicability | 5 | 5/5, accuracy 1.00 | Synthetic expected labels; not human-adjudicated |
| Policy order guards | 5 | 5/5 | Synthetic contract cases |
| Citation and abstention | 4 | 4/4; invalid citation rejected | Synthetic contract cases |
| Retrieval | 12 query-method checks | Vector Recall@5/MRR@10 1.00/1.00; lexical 0.25/0.25; union 1.00/1.00 | Recomputed from saved Phase 6 synthetic benchmark evidence, not a new live retrieval run |
| Phase 6 answer coverage | 1 response, 4 consulted themes | 2/4 covered; proxy coverage 0.50 | Case-insensitive phrase proxy; omitted themes: afternoon recharge and two-hour drain |
| SQL correctness | 12 | 12/12 passed; negative-percentage denominator was 4 known reviews | Hand-authored expected aggregates over transaction-local synthetic tables |

The rows contain 48 deterministic checks. Their pass result validates fixture outputs and scorer invariants; it is not an estimate of production quality. The answer theme labels are author-authored. All checked citations resolved, and the intentionally invalid citation case was rejected. A separate fault-injection unit test makes an invalid citation appear accepted and confirms that case fails the regression gate.

## Independent quality assessments still pending

- **ABSA:** Aspect and per-aspect sentiment accuracy need independent labels on original review text. The existing predictions and regression history are not ground truth.
- **Overall sentiment:** The exact BiLSTM training subset and held-out evaluation evidence are unavailable.
- **Ticket classification and policy applicability:** Current synthetic contract scores are not independent accuracy results. Human annotations remain pending.
- **Answer coverage:** The fixture's theme inventory needs independent adjudication; phrase matching does not measure semantic faithfulness.
- **Support draft usefulness:** No independent support reviewer labels are available.
- **Summarization:** Factuality and coverage require a separately approved label set.

Use [the labeling rubric](../ai/EVALUATION_LABELING_RUBRIC.md) for future annotations. The compact actual scorer outputs and hashes are in [PHASE8_BASELINE.json](PHASE8_BASELINE.json); the model inventory and caveats are in [MODEL_CARD.md](../ai/MODEL_CARD.md).

## Reproducibility identifiers

- Dataset SHA-256: `5fa61f3888428df1e2a5e1496844a5a7e8a5f86d7f8a05789434ee0b220d2e72`
- Config SHA-256: `7574b55f6dabd7dd9b9a46d8910d8d1206b3824da1686551550e70ae0c5959a8`
- Model identity manifest SHA-256: `dbbfbe2e81735ff2b8f98eba98080b9d4f6c37e935d198e9e1083fa271d31597` (not a weight checksum)
- Prompt hashes and scorer environment: [PHASE8_BASELINE.json](PHASE8_BASELINE.json)

## Validation and remaining acceptance review

The complete focused Phase 8 command passed **14 tests with no skips**. This includes all seven previously skipped integration tests, the authenticated API-to-RQ run, DB constraints, concurrent duplicate rejection, success/failure/retry reconciliation, call-level trace persistence/redaction, and no ingestion row records or counters. Repository-wide Ruff lint and formatting checks, and `mypy app verify_compose.py`, passed. Four existing Phase 6/7 files received formatting-only changes.

The persisted run is a reproducible synthetic regression baseline, not a production quality guarantee. Independent ABSA and sentiment labels, human-adjudicated ticket/policy cases, answer-theme adjudication, and support draft usefulness remain pending. The trace artifact [PHASE8_TRACE_EXAMPLE.json](PHASE8_TRACE_EXAMPLE.json) records actual persisted rows from the mocked provider integration test; it is not a live model call. No external judges or vendor observability tools were used.
