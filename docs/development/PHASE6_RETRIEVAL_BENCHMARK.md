# Phase 6 review retrieval baseline

## Frozen benchmark

The benchmark fixture is [phase6_benchmark_fixture.json](../../backend/scripts/phase6_benchmark_fixture.json). It contains 10 synthetic reviews across two synthetic products and four hand-authored queries with explicit relevance IDs. The judgments are scoped to this synthetic fixture; they are not a human-labeled production evaluation set and support no general quality claim.

The runner is [phase6_retrieval_benchmark.py](../../backend/scripts/phase6_retrieval_benchmark.py). It runs the production review indexing and retrieval code against an empty, dedicated PostgreSQL database migrated through `head`. It refuses to seed a database with unrelated rows and supports resuming only the exact frozen fixture. Use the already cached MiniLM checkpoint at revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`; no model download is performed. The JSON-lines bridge uses a local model-capable Python when the backend environment itself has no PyTorch.

For a new disposable database, configure the usual `REVIEWIQ_POSTGRES_*` variables and `REVIEWIQ_EMBEDDING_PYTHON`, then run from `backend/`:

```powershell
uv run --locked python -m scripts.phase6_retrieval_benchmark
```

The runner retrieves up to 10 results per query so MRR@10 uses a complete top-10 list; Recall@5 is calculated from the first five. It reports both metrics averaged over the four queries for vector-only, English PostgreSQL FTS-only, and the deterministic vector-first deduplicated union. It also records per-query ranks, product-filter violations, duplicate count, repeat stability, fixture/config SHA-256, PostgreSQL/pgvector versions and embedding version. It does not run RRF or reranking. Keep the database disposable; the runner creates schema and fixture records and does not drop/reset databases.

## Measured run — 2026-12-01

The exact output is [PHASE6_RETRIEVAL_BENCHMARK.json](../reports/PHASE6_RETRIEVAL_BENCHMARK.json): PostgreSQL 16.10, pgvector 0.8.0, Python 3.11.14 for the runner, and Python 3.10.19 / PyTorch 2.9.1+cpu / Transformers 4.57.3 for the selected MiniLM revision. The isolated database contained 10 indexed reviews; a repeat invocation added zero rows. Scores:

| Method | Recall@5 | MRR@10 | Product filter violations | Duplicate hits | Stable repeat |
|---|---:|---:|---:|---:|---|
| Vector | 1.00 | 1.00 | 0 | 0 | Yes |
| PostgreSQL FTS | 0.25 | 0.25 | 0 | 0 | Yes |
| Deterministic union | 1.00 | 1.00 | 0 | 0 | Yes |

These are descriptive results on four queries only. The FTS result shows that the frozen natural-language queries do not consistently match the current all-term English FTS behavior. The build plan specifies recording the baseline but sets no minimum retrieval score; do not interpret this small result as broad quality evidence or add rank fusion based on it.

Dataset SHA-256: `2d3522eca2f991279883f6d10f895d7be75d9505d70134b21c7e9bc1e06e588f`  
Config SHA-256: `62d7119cb68420da1affcb917643729bf934984359a2dacdce4f9c7883217c1f`

## One live Ollama attempt

Ollama was available with `qwen3.5:2b`. One mixed request was made with four product-scoped review hits and SQL metric filters on the battery aspect. The database contains the persisted retrieval run and model-run trace (`ollama`, `qwen3.5:2b`, prompt version `review-qualitative-1`, prompt SHA-256 `d8a86c7878a8036ade073f63155cc870e9d579db6377283f65ed01efa55cb39f`, status `succeeded`). The request did not produce a retrievable response artifact because the initial runner failed while collecting environment metadata after the request returned. No second provider call was made. Therefore the qualitative answer, returned citation IDs, and SQL response values from this live invocation are **not verified**; the persisted candidate citations in the retrieval run are not evidence that the response cited them. Existing deterministic tests separately verify SQL metric authority, citation membership, and pre-generation abstention.
