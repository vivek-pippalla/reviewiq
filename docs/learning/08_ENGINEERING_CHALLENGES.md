# Engineering challenges backed by evidence

Use situation → action → result when telling these stories. State your own contribution accurately and point to the corresponding artifact.

| Challenge | What changed and why | Evidence and trade-off |
| --- | --- | --- |
| Reliable numeric and qualitative answers | Bounded SQL intents own numeric outputs. Qualitative generation chooses prepared exact excerpts; validation can preserve SQL and separately expose extractive evidence when generation fails. | [Phase 6 redesign](../architecture/ARCHITECTURE_DECISIONS.md#phase-6-qualitative-evidence-contract) and [intelligence.py](../../backend/app/intelligence.py). Less free-form, easier to attribute. |
| Stale approvals and overly broad edits | Bind decisions to the current revision. Require exact sourced passages in the supported edit contract. | [support.py](../../backend/app/support.py), [support design](../development/PHASE7_SUPPORT.md). Conservative edits constrain flexibility. |
| Reproducible service-backed checks | Release verification recorded a pending fixture row, shared queue interference and a migration hitting a short web query budget. Corrections included fixture lineage, isolated queues and a bounded migration timeout. | [Release review](../reports/RELEASE_REVIEW.md) and [migration environment](../../backend/migrations/env.py). Isolation improves repeatability; it does not remove all setup dependencies. |
| Patching without changing model behavior | Upgrade compatible image bases and CPU libraries, then exercise the existing offline model paths. | [Release evidence](../reports/TEST_REPORT.md). Residual OS findings and exact CPU wheel audit limits stayed documented. |
| Recovery across database and filesystem | Stop writers and restore a verified database dump with matching private uploads into a separate project. | [Recovery workflow](../../scripts/recovery.sh) and [release review](../reports/RELEASE_REVIEW.md). Coordinated downtime simplifies consistency. |

**Interview question:** Why did you avoid adding rank fusion after lexical underperformed? The result was four synthetic queries. The implemented union is a stable baseline. A broader, independently judged corpus would make an alternative ranking experiment meaningful.
