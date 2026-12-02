# ReviewIQ architecture

Phase 1 provides a FastAPI application and one separate RQ worker. The API factory validates settings at startup. Liveness stays independent of infrastructure. Readiness checks PostgreSQL, including the vector extension, and Redis using bounded timeouts. The worker executes a named smoke task and returns a bounded, short-lived result. No model loads during startup.

The local Compose project publishes only the API on loopback. The API and worker share a private network with PostgreSQL and Redis. PostgreSQL and Redis have persistent data volumes, and the services share a persistent Hugging Face cache. The legacy Flask application and its Compose file are separate from this foundation.

For the target modular monolith, approved technology boundaries and data ownership, see [BUILD_PLAN](../development/BUILD_PLAN.md) and [architecture decisions](ARCHITECTURE_DECISIONS.md).

For P9, Streamlit currently documents Python 3.11 and 3.12 support. Treat Python 3.10 as a backend fallback. Streamlit installation and runtime checks remain P9 work. [Streamlit runtime requirements](https://docs.streamlit.io/get-started/installation/command-line)

Phase 2 adds typed auth and catalog routes, business rules in services, and repositories backed by a request-scoped SQLAlchemy session. The audit and model-run tables provide the internal persistence contracts for later phases. See [database details](DATABASE.md) and [API contracts](API.md).
