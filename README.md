# ReviewIQ

**Local-first Customer Review Intelligence & Support Operations Copilot**

ReviewIQ helps an analyst investigate what customers said about a product and helps a support agent draft a response from approved documents. Both workflows keep the original evidence one click away. This portfolio project runs on a developer workstation with synthetic reviews, policies and tickets.

## Two journeys

For a guided study path and interview practice, start with the [learning roadmap](docs/learning/00_LEARNING_ROADMAP.md). The [case study](docs/portfolio/CASE_STUDY.md) summarizes the verified release.

| Review Intelligence | Support Operations |
| --- | --- |
| Import a review CSV and inspect accepted, duplicate and rejected rows. Queue enrichment, then index the review. Filter by product, time window, pipeline and aspect. | Upload a versioned policy or troubleshooting document, wait for extraction and approve it. Classify a ticket and retrieve applicable guidance. |
| Ask for review counts to see typed SQL totals. Ask a supported qualitative question to see cited review text. | Inspect the exact passages included in the proposed reply. Approve or reject a revision and inspect its decision history. Finalization stays inside the application. |

![A product-scoped battery question with the cited customer review](frontend/demo/screenshots/review-indexing-cited-answer.png)

![An approved support draft with evidence and ticket history](frontend/demo/screenshots/support-approved-history.png)

[Watch the 24-second release walkthrough](frontend/demo/release-walkthrough.webm) · [All 18 Phase 9 screenshots and captions](frontend/demo/screenshots/README.md)

## Run on Windows

Use Windows PowerShell and Docker Desktop in Linux container mode. Provision the trusted BiLSTM/tokenizer pair, spaCy English data, the two Hugging Face snapshots and the two local Ollama tags before setup. The three application images reported 5.78 GB of image sizes in the accepted local build, before accounting for shared layers. The two Ollama files add about 4.61 GB. Allow additional space for Docker build cache, Hugging Face weights, PostgreSQL and backups. The CPU reference laptop has 16 GB RAM. These figures describe the reference setup. [Provisioning, configuration and troubleshooting](docs/development/LOCAL_STARTUP.md)

From the checkout root, run first-time setup. It builds the images, migrates the database, starts the five services and prompts privately for distinct admin, analyst and support passwords.

```powershell
.\setup.ps1 -Demo
```

Open **http://127.0.0.1:8501**. Use `admin@demo.invalid`, `analyst@demo.invalid` or `support@demo.invalid` with the password you set. The demo guide creates the products and imports the synthetic fixtures. OpenAPI is available at **http://127.0.0.1:8000/docs**. Docker supplies Python for normal use. [Demo and recording walkthrough](frontend/DEMO_GUIDE.md)

```powershell
.\start.ps1
.\stop.ps1
```

Start reuses the generated secrets and applies pending migrations. Stop preserves project volumes. If PowerShell reports that running scripts is disabled, use the following in the current PowerShell process.

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned -Force
```

From Command Prompt, invoke PowerShell explicitly. Opening a `.ps1` directly from CMD can launch its associated editor.

```cmd
powershell -NoProfile -ExecutionPolicy RemoteSigned -File setup.ps1 -Demo
powershell -NoProfile -ExecutionPolicy RemoteSigned -File start.ps1
powershell -NoProfile -ExecutionPolicy RemoteSigned -File stop.ps1
```

## Architecture and design

Streamlit calls FastAPI over HTTP. PostgreSQL 16 stores original reviews, versioned predictions, approved document chunks, embeddings, decisions and execution traces. Redis delivers jobs to a Linux RQ worker. PostgreSQL owns job status and retry history. The API and worker use local Ollama, pre-staged CPU models and a private upload volume. The release stack uses `compose.yaml`. The historical Flask/MySQL project has a separate entry point.

- **Numbers and text use different evidence.** A bounded question grammar selects SQL or retrieval. SQL supplies counts and denominators. MiniLM cosine search and English full-text search retrieve scoped passages. Citation checks and abstention constrain generated responses.
- **Human decisions are durable.** A decision targets a specific draft revision. A later revision links back to the prior action. The application has no outbound delivery, refund or order-mutation integration.
- **Local access is role-scoped.** Browser sessions hold their own login state. FastAPI checks role and resource access. PostgreSQL and Redis have no published release ports. Keep environment files, upload volumes and backups private.

[System and sequence diagrams](docs/architecture/ARCHITECTURE.md) · [Database relationships](docs/architecture/DATABASE.md) · [API contracts](docs/architecture/API.md) · [Security and recovery](docs/development/LOCAL_STARTUP.md)

## Evidence and limits

The frozen Phase 8 suite recorded **48 passed, 0 failed** on synthetic fixtures. The four-query, ten-review retrieval benchmark recorded mean Recall@5 / MRR@10 of 1.00 / 1.00 for vector and union, and 0.25 / 0.25 for full-text search. These fixtures check expected behavior. Independent human assessment of model accuracy, summary fidelity and draft usefulness remains open. English-first retrieval, bounded question grammar and text-based PDF extraction limit coverage. Scanned PDFs need an upstream text source. [Evaluation baseline](docs/reports/PHASE8_BASELINE.md) · [Retrieval benchmark](docs/development/PHASE6_RETRIEVAL_BENCHMARK.md) · [Release gates, open security findings and test results](docs/reports/RELEASE_REVIEW.md)

## Developer and attribution references

| To inspect | Where to start |
| --- | --- |
| Develop, test, recover or roll back | [Operator and developer guide](docs/development/LOCAL_STARTUP.md) |
| Understand model provenance, hardware, failure modes and third-party terms | [Model card](docs/ai/MODEL_CARD.md) |
| Reproduce synthetic inputs and understand historical data restrictions | [Dataset card](docs/ai/DATA_CARD.md) |
| Review decisions, acceptance and historical evidence | [ADRs](docs/architecture/ARCHITECTURE_DECISIONS.md) · [Phase status](docs/reports/PHASE_STATUS.md) · [Test report](docs/reports/TEST_REPORT.md) |

Original project code is [MIT licensed](LICENSE). External model weights and historical training data remain excluded and retain separate terms. See [third-party notices](THIRD_PARTY_NOTICES.md). The published source release passed [GitHub Actions run 13](https://github.com/vivek-pippalla/reviewiq/actions/runs/47772819436) at commit `33b28f8`. Windows with Linux containers is the documented operator path. The release remains scoped to local synthetic demonstration.
