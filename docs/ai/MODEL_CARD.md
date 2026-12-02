# ReviewIQ Phase 8 model card

**Version:** Phase 8 baseline `core_regression_v1` `1.0.0`  
**Status:** System behavior is frozen for evaluation. Representative quality claims remain pending where independent human labels are unavailable.

## Intended use

ReviewIQ organizes customer review evidence, answers questions from approved sources, and prepares support drafts for human review. It does not make refund, warranty, or other final support decisions. Evaluation fixtures are synthetic and are suitable for deterministic regression checks, not estimates of production accuracy.

## Model and prompt inventory

| Component | Configured identity | Evaluation status |
| --- | --- | --- |
| ABSA primary | Qwen `qwen3.5:2b` via Ollama | Independent aspect and sentiment accuracy pending human annotations |
| ABSA fallback | `yangheng/deberta-v3-base-absa-v1.1` | Independent accuracy pending |
| Overall sentiment | Legacy BiLSTM (`legacy-bilstm-v1`) | Exact training subset and historical test evidence unavailable; quality pending |
| Summarization | Qwen `qwen3.5:2b`; FLAN-T5-small disabled as automatic fallback | Factuality and coverage evaluation pending |
| Knowledge answers | Qwen `qwen3.5:2b` | Citation and abstention contracts have deterministic regression coverage; semantic quality needs adjudicated examples |
| Review intelligence | Qwen `qwen2.5:3b` | Uses persisted review evidence; representative answer quality remains limited by the small synthetic benchmark |
| Support drafts | Qwen `qwen2.5:3b` | Usefulness and policy fidelity pending independent support reviewers |
| Review embeddings | `sentence-transformers/all-MiniLM-L6-v2`, revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41` | Retrieval benchmark uses a small synthetic fixture |

The evaluation manifest hash identifies configured model names and component versions. It is **not** a checksum of model weights. Provider-reported token counts are recorded only when returned; latency is measured locally for each call.

## Evaluation evidence

The current frozen fixtures check support classification, policy applicability, order guards, citation handling, analytics SQL, retrieval ranking, and a phrase-match proxy for answer theme coverage. Current fixture outputs and hashes are in [the Phase 8 baseline report](../reports/PHASE8_BASELINE.md). Ticket and policy labels are synthetic expected outputs, not independent customer annotations. Retrieval scores are recomputed from the saved Phase 6 synthetic benchmark artifact.

One authenticated API submission completed through the shared PostgreSQL/Redis RQ ledger. It persisted 48 of 48 deterministic fixture checks in a disposable database; the actual job/run IDs, hashes and environment are recorded in the baseline report. The database was dropped after the test. This reproducible synthetic run does not establish production accuracy.

## Known limits and evaluation policy

- There is no independently annotated ABSA dataset checked in. Follow the aspect and sentiment rubric and report accuracy as pending until independent labels are available.
- The exact historical BiLSTM training subset and its untouched test evidence are unavailable.
- The Phase 6 answer coverage score is an exact phrase proxy over one synthetic response. It does not judge semantic faithfulness; the fixture's theme inventory is author-authored and not adjudicated.
- Support classification and policy cases are small synthetic contract fixtures. Their accuracy is not a production quality estimate.
- No independent support reviewer labels are available for draft usefulness.
- External evaluation judges and observability platforms are not used.

See [the labeling rubric](EVALUATION_LABELING_RUBRIC.md) for annotation and adjudication procedures. Do not train or tune models from these fixtures.
