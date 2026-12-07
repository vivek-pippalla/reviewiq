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

## Reconstruction labs with reference solutions

Prerequisites: Python lists/dictionaries, functions and exceptions; for the API/ledger labs, basic HTTP and SQL transactions. All examples below are educational simplifications within this document. Do not replace the application or run against its demo database. First implement from the steps, then compare with the reference. Use the source links in chapters 03–06 for production contracts.

### 1. Preprocessing and binary classification

Implement HTML removal, ASCII-letter filtering, lowercase conversion, toy vocabulary lookup, post-padding and a supplied-score threshold. Use a supplied score rather than inventing trained weights.

```python
import re

def predict_toy(text, score, vocabulary, length=4):
    clean = re.sub(r'<.*?>', '', text)
    clean = re.sub(r'[^a-zA-Z\s]', '', clean).lower().strip()
    ids = [vocabulary.get(word, 1) for word in clean.split()][:length]
    ids += [0] * (length - len(ids))
    return ids, ('positive' if score >= 0.5 else 'negative')
```

With `Great battery!`, vocabulary `{great:2,battery:3}` and score 0.5, expect `[2,3,0,0]` and positive. This toy split is not the persisted Keras tokenizer. Explain why replacing that tokenizer would invalidate real model inputs.

### 2. Aspect extraction and aggregation

Use supplied noun-span annotations instead of requiring a parser download. Normalize display to screen; group evidence labels by key; preserve each span. Reference aggregation:

```python
def aggregate_toy(labels):
    values = set(labels)
    if {'positive', 'negative'} <= values:
        return 'mixed'
    return next((x for x in ('positive','negative','neutral') if x in values), 'unknown')
```

Two screen spans labeled positive/negative produce mixed. No spans produce unknown. Next annotate clause targets manually and reject ambiguous pronoun inheritance. Compare your decisions with `_token_key`, `_clause_spans` and `analyze_absa`; supplied annotations isolate aggregation from parser quality.

### 3. Pooling and cosine

Implement weighted coordinate sums, valid-token division and Euclidean normalization. Reference pseudocode:

```text
assert at least one mask value is 1
mean[j] = sum(mask[i]*hidden[i][j]) / sum(mask)
norm = sqrt(sum(mean[j]^2))
reject norm == 0
unit[j] = mean[j]/norm
cosine(a,b) = dot(a,b)/(norm(a)*norm(b))
```

Use chapter 05's three-token example: expected unit vector `(0.7071,0.7071)`. Change the masked padding vector arbitrarily; the result must stay identical. This is a useful invariant, not a model-quality test.

### 4. Hybrid retrieval and citation validation

Implement insertion-ordered union, then reject IDs absent from supplied evidence:

```python
def union_toy(vector_ids, lexical_ids):
    return list(dict.fromkeys(vector_ids + lexical_ids))

def validate_toy(answer, citations, available):
    if not answer.strip() or not citations or any(c not in available for c in citations):
        raise ValueError('invalid_answer')
```

`[A,B] + [B,C]` must yield `[A,B,C]`. Citation D fails. Add a separate abstention branch requiring empty text/IDs. Explain why semantic support still requires assessment.

### 5. Validated API and persistence

Design a miniature product-create endpoint: typed nonempty external ID/name, authenticated administrator, bound INSERT, audit INSERT, commit. Reference transaction:

```text
validate request; reject non-admin
BEGIN
INSERT product using bound values (unique external_id)
INSERT audit(actor, product_id, event)
COMMIT
on uniqueness violation: ROLLBACK and return 409
on audit failure: ROLLBACK entire operation
return 201 with product identity
```

Write the FastAPI/Pydantic handler as an exercise, using the existing `routes.py` product handler as the reference solution. Expected: invalid input 422, unauthorized role denied, duplicate 409, and no unaudited product if the audit write fails. Do not interpolate user strings into SQL.

### 6. Retryable background work

Build an in-memory ledger with `{state, token, attempts, outcomes}`; simulate delivery separately. Reference transition algorithm:

```text
claim only queued work; increment attempts; issue fresh token
before publishing: require running state and matching unexpired token
commit business outcome and ledger outcome together
transient failure: retry_wait if attempts < 3, otherwise failed
permanent failure: failed
```

Pause A, expire its claim, issue B a new token, then resume A. Expected: A cannot publish. In-memory simulation teaches transitions but lacks cross-process safety; production uses SQL locks/constraints and leases. Explain why a second provider call can still occur without a second committed business effect.

### 7. Human approval state machine

Store a current action ID/revision and immutable history. Editing creates a child, superseding the old action; approving requires matching current identity/revision and valid sources. Reference guard:

```text
lock ticket
if expected action/revision != current: reject 409
if approving: revalidate source applicability
insert immutable decision and audit; update ticket state
commit together
```

Two readers open revision 1; one edits to 2. The other's approval of 1 must fail. For an exact replay, return the recorded result only when actor, key, revision, decision and reason agree. Explain why checking only ticket ID is insufficient.

### 8. Synthetic evaluation harness

Create two ranked outputs with explicit relevance judgments. Reference scorers:

```python
def recall(ranked, relevant, k):
    return len(set(ranked[:k]) & relevant) / len(relevant) if relevant else 0.0

def rr(ranked, relevant, k):
    return next((1/i for i,x in enumerate(ranked[:k],1) if x in relevant), 0.0)
```

For `[A,B,C]` and `{B,C}`, Recall@2=0.5 and RR@3=0.5. A second query with no hit yields MRR=0.25. Record fixture/version, judgments and outputs; deliberately corrupt a citation and ensure that case fails. Define empty-relevance policy explicitly. Passing these cases proves scorer behavior only; independent human quality remains unmeasured.
