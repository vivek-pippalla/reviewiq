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

## Release artifact and license notes

Inspect the deployed Ollama tags with `ollama list`. The reference local inventory contained `qwen3.5:2b` digest prefix `0689d44085e0` (2,683,396,812 bytes) and `qwen2.5:3b` prefix `357c53fb659c` (1,929,912,432 bytes). CPU inference, one Linux worker and offline Hugging Face mounts are the tested configuration. Per-call timings are workload and machine dependent.

| Artifact | Runtime and failure behavior | Upstream attribution |
| --- | --- | --- |
| Overall BiLSTM and tokenizer | Paired Keras and pickle assets, pinned hashes, 320-token padded input. Native positive/negative output is stored separately from the ABSA-derived mixed decision. The original training sample is unavailable. | Local legacy artifacts, clearance unresolved. [Dataset history](DATA_CARD.md) |
| Qwen3.5 2B | Local Ollama for ABSA, summaries and knowledge generation. Short reviews (at most 15 words) pass through. On long-review summary failure the release preserves source text and attempted-provider provenance. | Qwen lists Apache-2.0 for the upstream checkpoint. [Publisher card](https://huggingface.co/Qwen/Qwen3.5-2B) |
| Traditional ABSA v6 | Local spaCy English parser and aspect-conditioned DeBERTa fallback. Extracted aspects and sentiment can miss implicit or mixed language. | The checkpoint publisher lists MIT. Verify exact redistributed artifact and parser data notices separately. [DeBERTa card](https://huggingface.co/yangheng/deberta-v3-base-absa-v1.1) |
| MiniLM-L6-v2 | Pinned revision above, 384-dimensional embedding for reviews and document chunks. Cosine similarity and FTS search only within permitted scopes. Synthetic ranking results are in the benchmark. | Sentence Transformers lists Apache-2.0. [MiniLM card](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) |
| Qwen2.5 3B | Local Ollama for review explanations and support drafts. Rejected selections, timeout or inadequate evidence can produce abstention/manual handling. | The 3B Ollama tag carries the **Qwen Research License Agreement**. Check the specific tag terms before distribution or reuse. [Ollama tag and license](https://ollama.com/library/qwen2.5:3b) |
| FLAN-T5-small | Base candidate retained. Historical optional fine-tuned checkpoint `vivek-pippalla1427/reviewiq-flan-t5-small` revision `e2556293d612b3b5fb3cc1f1d6037649b0416a3e` is disabled in release Compose. No release training or new evaluation of this artifact. | Google lists Apache-2.0 for the base checkpoint. Derivative and training data clearance are separate. [Base model card](https://huggingface.co/google/flan-t5-small) |

Backend package pins and resolution are in [pyproject.toml](../../backend/pyproject.toml) and [uv.lock](../../backend/uv.lock). Extra CPU worker packages are in [requirements-nlp.txt](../../backend/requirements-nlp.txt). Streamlit, HTTPX and Pydantic frontend pins are in [requirements.txt](../../frontend/requirements.txt). PostgreSQL, pgvector, Redis, Docker base images, Python packages, Ollama models and data retain their own notices. Dependency pins identify versions. Project-wide distribution rights and independent human model-quality assessment remain open.

The release host's `/api/show` response identified Q8_0 for Qwen3.5 and Q4_K_M for Qwen2.5, with Apache 2.0 and Qwen Research License texts respectively. The mounted DeBERTa cache contained revision `10c9dff335a44073e1352360c3a7bc54dc58eb01`. The release adapter nlp_runtime.prepare_absa defaults to this pinned revision. REVIEWIQ_DEBERTA_REVISION overrides it; REVIEWIQ_DEBERTA_PATH selects local files and reports revision as unknown. Direct canonical absa._load_classifier uses an optional environment revision instead of that default.

Installed Python package metadata identifies FastAPI and SQLAlchemy as MIT, RQ as BSD-2-Clause, the redis Python client as MIT, psycopg as LGPLv3, Torch as BSD-3-Clause and Transformers as Apache 2.0. The redis client and Redis server are separate distributions. Preserve each upstream distribution's notices and review the exact container and model terms before redistributing a bundled image.
