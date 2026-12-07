# Five-minute interview demo

Prepare synthetic accounts, approved policy and indexed reviews using the [operator guide](../development/LOCAL_STARTUP.md) and [demo guide](../../frontend/DEMO_GUIDE.md). Use a dedicated local project. Keep credentials and tokens off screen.

| Time | Show | Explain |
| --- | --- | --- |
| 0:00–0:45 | Customer Review Intelligence overview | Two workflows and the boundaries between Streamlit, FastAPI, the database, the worker and Ollama. |
| 0:45–2:00 | Review import outcomes, an enriched/indexed record, then a numeric and a cited qualitative question | Data can exist before search indexing. SQL supplies aggregates. Open the cited snippet and identify the product and evidence scope. |
| 2:00–3:30 | Approved policy, a synthetic support ticket and its revision history | Applicability checks precede drafting. Point to a passage and show how a human decision is tied to its revision. |
| 3:30–4:15 | Evaluation and audit views | Distinguish deterministic fixture checks, model trace and actor history. Use the isolated deliberate failure demo only if it is already prepared. |
| 4:15–5:00 | Release evidence and one engineering trade-off | Explain the database/queue split or recovery unit, then state that the release is scoped to local synthetic demonstration. |

Have the [existing screenshots](../../frontend/demo/screenshots/README.md) and [recording](../../frontend/demo/release-walkthrough.webm) available if CPU generation takes longer than the slot. They show captured behavior at the time and may display earlier terminology. Do not claim a recorded response just ran.

**Likely follow-up:** What if the model is unavailable? Show where the app exposes unavailable generation, preserved metrics, abstention or manual handling, depending on which page is in view.
