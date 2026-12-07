# What ReviewIQ does

ReviewIQ is a local portfolio application for **Customer Review Intelligence** and support operations. An analyst can import reviews, enrich and index them, then inspect SQL metrics or ask a question answered with source excerpts. A support user can inspect a proposed draft based on approved policy, then decide what to do with that revision. Both journeys expose evidence and provenance.

```mermaid
flowchart LR
  Browser --> UI[Streamlit]
  UI --> API[FastAPI]
  API --> DB[PostgreSQL and pgvector]
  API --> Q[Redis delivery]
  Q --> W[RQ worker]
  W --> DB
  W --> Assets[Local model assets]
  API --> Ollama[Host Ollama]
  W --> Ollama
  API --> Uploads[Private upload volume]
  W --> Uploads
```

**Why this split?** Review data, result versions and approval state need a durable relational home. Model work may take seconds or fail independently. Streamlit owns the presentation session, the API owns access rules, and PostgreSQL owns persisted business state. The queue helps schedule long work. Follow [frontend/app.py](../../frontend/app.py), [backend/app/main.py](../../backend/app/main.py) and [Compose](../../compose.yaml).

**Why local?** The demo can use provisioned CPU models and a private stack on a developer workstation. Hosted models and managed databases would simplify some operator tasks, while increasing external dependencies and changing the data and security boundary. Current limits include a single demo organization, synthetic evidence and no automatic customer sending.

**Interview question:** What is your strongest design decision? Explain why the model is allowed to select grounded evidence while SQL owns numeric answers and a human owns support approval. Point to [intelligence.py](../../backend/app/intelligence.py) and [support.py](../../backend/app/support.py).
