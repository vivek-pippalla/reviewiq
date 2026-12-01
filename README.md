# ReviewIQ

**ReviewIQ is a local-first customer voice and support operations copilot.** It helps teams process customer reviews, identify sentiment and aspects, and answer support questions from approved product documents with citations. PostgreSQL stores source records and evidence; model-backed work runs through local services and the existing background worker.

ReviewIQ builds on the earlier [Amazon Review Multi-Task NLP System](https://github.com/vivek-pippalla/amazon-review-multi-task-nlp-system), replacing its standalone Flask/MySQL workflow with a FastAPI, PostgreSQL, and Redis/RQ application.

## Capabilities

- Import review CSV files through authenticated APIs and process jobs asynchronously with persisted status and retry support.
- Analyze overall sentiment with the existing BiLSTM model and perform aspect-based sentiment analysis (ABSA) with evidence and provenance.
- Summarize longer reviews with Qwen3.5 2B through Ollama, with an optional fine-tuned FLAN-T5-small fallback. Reviews of 15 words or fewer pass through unchanged. Provider failure returns the original review with explicit status and provenance.
- Ingest PDF, DOCX, and TXT documents. The worker extracts text, preserves source/version metadata, and splits it into deterministic page-aware chunks measured by the pinned MiniLM tokenizer.
- Embed and retrieve document chunks through PostgreSQL pgvector cosine search and PostgreSQL full-text search. Results are scoped to approved, current documents and deduplicated across both paths.
- Generate answers from retrieved source passages with citations to stored document chunks. When evidence is insufficient, the API abstains. Document text is treated as untrusted input.
- Administer document approval and revocation while preserving previous versions and source text.

## Architecture

```mermaid
flowchart LR
    Client[HTTP client] --> API[FastAPI]
    API --> PG[(PostgreSQL + pgvector + FTS)]
    API --> Redis[(Redis queue)]
    Redis --> Worker[Linux RQ worker]
    Worker --> PG
    Worker --> Uploads[(Private upload volume)]
    Worker --> Sentiment[BiLSTM + ABSA]
    Worker --> Summary[Qwen3.5 2B via Ollama\noptional fine-tuned FLAN-T5]
    Worker --> Embed[MiniLM-L6-v2 embeddings]
    API --> Embed
    API --> Retrieve[Approved document retrieval\nvector + full text]
    Retrieve --> PG
    API --> Ollama[Ollama Qwen3.5 2B]
    Ollama --> API
```

FastAPI handles authentication, validation, and API responses. Redis/RQ carries background jobs; PostgreSQL is the durable job ledger and source of truth. The worker performs document extraction, chunking, embedding, and review NLP. The API embeds retrieval queries with the same pinned MiniLM checkpoint used for document chunks. Grounded answers use Ollama and persisted retrieval evidence.

## Technology

- **API and worker:** Python 3.11 containers, FastAPI, SQLAlchemy, Alembic, Redis, RQ
- **Database:** PostgreSQL 16 with pgvector and PostgreSQL full-text search
- **NLP:** BiLSTM/Keras, Qwen3.5 2B through Ollama, Transformers/PyTorch, SentencePiece, spaCy, and the optional fine-tuned FLAN-T5-small checkpoint
- **Document processing:** pypdf for PDF extraction; standard-library ZIP/XML parsing for DOCX; UTF-8 for TXT
- **Embeddings:** `sentence-transformers/all-MiniLM-L6-v2`, pinned to revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`, 384 dimensions
- **Local infrastructure:** Docker Compose with API, Linux RQ worker, PostgreSQL, and Redis

There is no frontend application in the current implementation; use the HTTP API and its generated OpenAPI page.

## Local setup

### Requirements

- Docker Desktop configured for Linux containers and Docker Compose
- Access to the container registry and Python package indexes for the first image build
- Separately provisioned model assets described below
- Ollama with `qwen3.5:2b` available for summarization and grounded answer generation

### Configure and start

From the repository root, create the local environment file and set a unique PostgreSQL password. Keep this file private.

```cmd
copy .env.phase1.example .env.phase1
notepad .env.phase1
```

Provision the required assets at paths readable by Docker, or set the documented override variables in `.env.phase1`. The default model/cache mounts are local host paths; the Compose stack runs with Hugging Face offline mode enabled.

Apply database migrations, then start the stack:

```cmd
docker compose --env-file .env.phase1 -f compose.yaml run --rm api alembic upgrade head
docker compose --env-file .env.phase1 -f compose.yaml up --build --wait --wait-timeout 150
```

Verify service health and the worker queue:

```cmd
curl.exe -fsS http://127.0.0.1:8000/health/live
curl.exe -fsS http://127.0.0.1:8000/health/ready
docker compose --env-file .env.phase1 -f compose.yaml ps
docker compose --env-file .env.phase1 -f compose.yaml exec -T worker python -m app.worker smoke
```

The interactive API schema is available at `http://127.0.0.1:8000/docs`. Stop containers with `docker compose --env-file .env.phase1 -f compose.yaml down`; normal `down` retains named data volumes.

## Model assets

Model binaries, tokenizer files, Hugging Face caches, and datasets are not included in this repository. The Compose worker expects the following assets to be provisioned locally:

- **Overall sentiment:** `best_model.keras` and `tokenizer.pkl` in the repository root, mounted read-only at the configured worker paths. These form a matched artifact pair and the application verifies their expected hashes and tokenizer/model contract.
- **ABSA:** the local Hugging Face cache must include the configured DeBERTa fallback revision and the spaCy English model. `REVIEWIQ_HF_CACHE` and `REVIEWIQ_SPACY_PATH` in `.env.phase1` can point to the local cache and spaCy model directory.
- **Embeddings:** the pinned MiniLM revision above must be present in the Hugging Face cache mounted into both API and worker. The application is configured for offline/local-only loading and will not download it at runtime.
- **Summarization and grounded answers:** Ollama must be reachable at `REVIEWIQ_OLLAMA_URL` with `qwen3.5:2b` installed. The optional FLAN fallback uses `vivek-pippalla1427/reviewiq-flan-t5-small` at revision `e2556293d612b3b5fb3cc1f1d6037649b0416a3e`; provision that checkpoint in the same cache if fallback is enabled. Set `REVIEWIQ_SUMMARY_FLAN_ENABLED=false` to disable it.

Because these local assets are excluded, a fresh clone alone cannot run the complete NLP and retrieval workflow. Obtain and provision them only from sources you are authorized to use. Do not commit model files, caches, or review datasets.

## Experiment notebooks

The notebooks are separate from the production runtime:

- [`ReviewIQ_Dataset_Generator_Parallel.ipynb`](notebooks/summarization/ReviewIQ_Dataset_Generator_Parallel.ipynb) prepares and validates candidate summarization data.
- [`ReviewIQ_FLAN_T5_FineTuning .ipynb`](notebooks/summarization/ReviewIQ_FLAN_T5_FineTuning%20.ipynb) contains the separate FLAN-T5 fine-tuning experiment.

Training experiments were run separately from the application runtime. This README makes no claim about training outcomes or model quality.

## Evaluation and testing

The repository includes focused unit, API, and PostgreSQL-backed integration tests for the implemented phases. Recorded P4 evidence includes review-processing persistence, model provenance, retries, and source immutability. P5 evidence includes PDF/DOCX/TXT extraction checks, chunk bounds and provenance, PostgreSQL vector and full-text retrieval, access and approval filters, citations, abstention, retries, and a live Compose workflow.

The recorded P5 live workflow used the Linux RQ worker, actual CPU MiniLM embeddings, PostgreSQL persistence, and Qwen answer generation. It produced a cited answer for a supported charging question and abstained on unsupported refund eligibility. This is a functional integration sample, not a general quality benchmark. See the relevant phase acceptance records and test evidence in the private development workspace; those internal records are not part of the public repository.

## Project status

Phases 1–5 are complete and developer-approved. Phase 6 has not started. Summarization and retrieval quality evaluation remains deferred to P8.

## Repository layout

```text
backend/
  app/                 FastAPI, ingestion, NLP, embeddings, and retrieval
  migrations/          Alembic database migrations
  tests/               Backend tests and synthetic fixtures
  Dockerfile           API and worker image targets
notebooks/
  summarization/       Separate data preparation and fine-tuning experiments
compose.yaml           Local API, worker, PostgreSQL, and Redis stack
README.md
```

Local-only internal documentation, model assets, datasets, caches, and archived legacy files are excluded from this tree.

## Limitations

- The application is a local demonstration system, not a certified production service.
- Model artifacts and caches require separate authorized provisioning; a clean clone is not a complete offline runtime.
- PDF OCR is not implemented. Scan-only or unextractable PDF pages fail explicitly. DOCX and TXT do not receive invented page numbers.
- English full-text retrieval is used. Citation validation confirms citations refer to retrieved authorized chunks; it does not prove every generated statement is semantically entailed by those chunks.
- Broader NLP and RAG quality evaluation is deferred to Phase 8.

## License

No license file is currently included. No open-source license is claimed.
