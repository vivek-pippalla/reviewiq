# Practical exercises

Start with paper, source and synthetic fixtures. Run optional steps only on an isolated demo. The exercises do not require model downloads, app changes or database cleanup.

| Exercise | Task | Checkpoint |
| --- | --- | --- |
| Model roles and padding | Annotate “Sound is clear but the battery dies early.” Convert toy IDs `[7, 9]` to length 4, then contrast native binary and resolved overall outputs. | `[7, 9, 0, 0]` illustrates post-padding. Sound positive and battery negative can coexist. Inspect [sentiment.py](../../backend/app/sentiment.py). |
| Mixed evidence | Compare 8 positive / 2 negative units to 6 positive / 4 negative. Explain why this is not a calibrated score. | Shares 0.2 and 0.4 fall on either side of 0.35. Check eligibility and provenance in the actual resolver. |
| Cosine and retrieval metrics | Rank `[A, B, C, D]` with relevant IDs `{C, D}`. Calculate Recall@2, Recall@3 and RR@4. Compare vectors `(1,0)`, `(0,1)` and `(1,1)`. | 0, 0.5 and ⅓. From `(1,0)`, cosine is 0 to `(0,1)` and about 0.707 to `(1,1)`. Read [retrieval](05_RAG_AND_LLM.md). |
| Trace an invalid citation | Start at `validate_answer` and write down what should happen if an answer names an ID absent from the retrieved set. Then argue how a citation could be valid yet semantically misleading. | Membership alone cannot verify applicability. See [knowledge.py](../../backend/app/knowledge.py). |
| Trace a replay | Draw a job with two attempts. Let attempt 1 resume after attempt 2 claims. Locate the state and claim checks that prevent stale completion. | Distinguish transport delivery, ledger identity and current lease. See [ingestion_work.py](../../backend/app/ingestion_work.py) and [dispatch](../../backend/app/ingestion_dispatch.py). |
| Compute a denominator | Suppose there are 3 negative, 1 positive and 2 unknown overall results under the requested pipeline. Derive negative percentage and explain an empty cohort. | 3/4 = 75%, with 2 unknown reported separately. Find the SQL behavior in [analytics.py](../../backend/app/analytics.py). |
| Review an approval | Trace an approval request for revision 1 after a revision 2 edit. Find where the current revision and source passage checks are enforced. | A stale request cannot approve the newer revision. See [support.py](../../backend/app/support.py). |
| Build an evidence budget | Give one claim each supported by the hosted run, restored synthetic data and human quality labels. | CI and restore claims have recorded evidence. Human quality labels remain pending. See [verification](07_TESTING_AND_DEPLOYMENT.md). |

**Capstone:** deliver the [demo](10_INTERVIEW_DEMO.md), then explain one citation from source to screen and one recovery safeguard without notes.
