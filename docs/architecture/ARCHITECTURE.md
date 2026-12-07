# ReviewIQ architecture

## System and deployment

```mermaid
flowchart LR
    B[Browser] -->|loopback 8501| UI[Streamlit]
    U[Local API client] -->|loopback 8000| API[FastAPI]
    subgraph C[Linux Compose network]
        UI -->|HTTP JSON| API
        API --> DB[(PostgreSQL + pgvector)]
        API --> R[(Redis AOF)]
        R --> W[RQ worker]
        W --> DB
        API --> F[(Upload volume)]
        W --> F
    end
    W -->|host.docker.internal| O[Local Ollama]
    API --> O
    M[Read-only model assets] --> W
    M --> API
```

The UI uses the typed API client. FastAPI owns authentication, SQL reads, ticket transitions and synchronous grounded answers. The worker handles imports, NLP enrichment, document processing, review indexing and evaluation. A Compose project scopes the network and named volumes. Setup checks assets. Start waits for infrastructure, runs Alembic, then starts the application. The service health endpoints distinguish liveness from dependency readiness.

## Review ingestion and enrichment

```mermaid
flowchart LR
    CSV[Bounded CSV] --> API[API validates and hashes bytes]
    API --> Files[Private UUID storage key]
    API --> Job[PostgreSQL job ledger]
    Job --> Worker[RQ dispatch and worker leases]
    Worker --> Rows[Row outcomes and immutable reviews]
    Rows -->|Explicit enrichment request| NLP[BiLSTM, ABSA and summary]
    NLP --> Versions[Versioned results and model runs]
    Rows -->|Explicit admin indexing job| Index[MiniLM vector and English FTS]
```

## Customer Intelligence

```mermaid
sequenceDiagram
    actor Analyst
    Analyst->>UI: Choose product, pipeline, dates and question
    UI->>API: Authenticated intelligence request
    API->>API: Match supported intent
    alt Numeric query
        API->>DB: Parameterized aggregate
        API-->>UI: Typed counts and denominator
    else Qualitative query with evidence
        API->>DB: Scoped review retrieval and stored aspect evidence
        API->>Ollama: Select from candidate evidence
        API->>DB: Record attempt and retrieval identifiers
        API-->>UI: Validated explanation and review identifiers
    else Unsupported or insufficient evidence
        API-->>UI: Status and bounded response
    end
```

## Document retrieval

```mermaid
flowchart TD
    Upload[Admin uploads PDF, DOCX or TXT] --> Stored[Versioned original and checksum]
    Stored --> Extract[Worker extracts bounded text]
    Extract --> Chunk[Chunk with source and page where available]
    Chunk --> Embed[MiniLM embedding and FTS]
    Embed --> Approve[Admin approves ready version]
    Approve --> Filter[Filter approval, current version, dates, scope and category]
    Filter --> Union[Deduplicate lexical and vector hits]
    Union --> Generate[Local grounded answer]
    Generate --> Check[Check returned citation IDs or abstain]
```

## Support and human decisions

```mermaid
sequenceDiagram
    actor Agent
    Agent->>API: Open and classify ticket
    API->>DB: Persist state transition and audit event
    Agent->>API: Request draft for ticket version
    API->>DB: Retrieve approved passages and check applicable order evidence
    API->>Ollama: Select permitted passages
    API->>DB: Save validated revision, trace and citations
    API-->>Agent: Exact draft for review
    Agent->>API: Approve or reject current revision
    API->>DB: Save decision and audit transition
    DB-->>Agent: Ticket history via API
```

Missing guidance, invalid provider output or an unverified order can send a ticket to manual handling. Edits preserve cited text and regeneration links later revisions to prior ones.

## Evaluation and tracing

```mermaid
flowchart LR
    Admin -->|Submit suite| API
    API --> Ledger[Evaluation run linked to job]
    Ledger --> RQ[RQ worker]
    RQ --> Fixture[Frozen synthetic cases]
    Fixture --> Result[Persist result, metrics and manifest hashes]
    Result --> UI[Evaluation and Operations]
    Calls[Generation attempts] --> Trace[Model runs with request ID, latency, prompt hash, status and available usage]
    Lookup[Retrieval runs] --> History[Request and ticket evidence]
    Trace --> History
    History --> UI
```

[Schema and ER diagram](DATABASE.md) · [Route contracts](API.md) · [Decisions](ARCHITECTURE_DECISIONS.md)
