# Interview questions with answer checkpoints

Explain the mechanism first, then give the project example and one limitation.

| Question | Answer checkpoint |
| --- | --- |
| What does ReviewIQ solve? | Analysts can trace review patterns to original text. Support staff can draft from approved policy and record a human decision. Closer to an accountable workflow than a generic chatbot. [Project](01_PROJECT_EXPLAINED.md) |
| Why Streamlit and FastAPI? | A rapid Python UI uses a typed HTTP service. Session presentation and server authorization have separate responsibilities. [Stack](02_TECH_STACK.md) |
| What if a job is delivered twice? | The relational ledger tracks state and claims. Identity and transaction checks protect business effects, and retry budgets are bounded. [Backend](06_BACKEND_AND_DATABASE.md) |
| How does a JWT differ from a password hash? | A signed JWT carries expiring claims. Argon2id makes password guessing costly. The backend resolves the live role. [Backend](06_BACKEND_AND_DATABASE.md) |
| Why keep ABSA separate from binary sentiment? | Aspect labels attach to targets and evidence. The whole-review model emits one binary score. A resolver can preserve both and derive mixed with a heuristic. [ML/NLP](04_ML_AND_NLP.md) |
| What role does self-attention play? | Weighted token context from query/key agreement and value vectors. Classifiers, embedding encoders and generators use contextual representations for different outputs. [ML/NLP](04_ML_AND_NLP.md) |
| What happens when summarization fails? | Short input passes through. The release uses Qwen for long input, with source preservation and provenance on provider failure. FLAN remains disabled in release Compose. [ML/NLP](04_ML_AND_NLP.md) |
| Why hybrid search? | Semantic vectors and lexical matches may surface different evidence. Scope both before use and deduplicate. The recorded fixture cannot establish general superiority. [RAG](05_RAG_AND_LLM.md) |
| Why keep SQL outside model control? | Fixed catalog and typed filters make the numerator, denominator and result version inspectable. The generator cannot own arithmetic. [Backend](06_BACKEND_AND_DATABASE.md) |
| How do you constrain support decisions? | Check category and order applicability, validate the cited source, preserve evidence on edits and act on the current revision only. [Code walkthrough](03_CODE_WALKTHROUGH.md) |
| How do you know it works? | Cite deterministic, service-backed, browser and live provider evidence separately. Report the 48/48 fixture result with its scope and distinguish that from model quality. [Verification](07_TESTING_AND_DEPLOYMENT.md) |
| What would you improve before wider use? | Independently labeled evaluation, external reproduction, production security and operational recovery requirements. These are proposed work. [Release review](../reports/RELEASE_REVIEW.md) |

For a behavioral interview, choose one documented issue from [engineering challenges](08_ENGINEERING_CHALLENGES.md). Describe what symptom you observed, what invariant mattered, what changed and what the evidence actually proved.

## Advanced answers and follow-ups

**Why does padding require masking in MiniLM?** Contextual output includes padded positions; averaging them changes the representation with batch padding length. Multiply each hidden vector by its attention mask, divide by valid-token count, then normalize. A zero denominator is guarded, and invalid vectors are rejected. **Follow-up:** Why normalize again after averaging review chunks? Averaging unit vectors generally changes magnitude; normalization restores the cosine representation. Chunk averaging also loses ordering and weights chunks equally, which is a limitation.

**Does a lease guarantee exactly-once execution?** No. A worker may execute a provider call before losing its lease. Claim tokens and guarded database writes prevent stale publication, not duplicate external computation. PostgreSQL owns business state while Redis transports work. **Follow-up:** Why not keep a row locked during inference? It would block other work for unpredictable latency; reserve/version checks permit shorter transactions.

**How is mixed sentiment learned?** The BiLSTM is binary. Aspect-level mixed is an aggregation of positive and negative evidence for one target; whole-review mixed is a separate evidence-balance heuristic with threshold 0.35 and successful BiLSTM prerequisite. **Follow-up:** Is 0.4 confidence? No, it is a count share, affected by evidence segmentation, not calibrated correctness probability.

**Why does a citation not eliminate hallucination?** Membership proves the source was available, not that the answer follows from it. Knowledge answers validate IDs; review explanations constrain selections; support additionally validates exact passages and applicability. **Follow-up:** Can an exact quote still mislead? Yes, it may omit a relevant exception or not apply to the customer. Human approval and independent semantic evaluation remain necessary.

**Why preserve old result versions?** A new model or pipeline output must not rewrite the evidence behind an older answer. Explicit pipeline/result identifiers make retrieval and analytics attributable. **Follow-up:** Does a model name prove reproducibility? No; checkpoint revisions, preprocessing, prompt/configuration and runtime also matter. Manifest hashes are not weight hashes.

**What does 48/48 establish?** Frozen synthetic contract checks passed, including saved ranking and phrase-coverage scoring. It does not establish 100% model accuracy. **Follow-up:** How would you measure quality? Independently label original evidence, keep tuning/test sets separate and report per-task metrics, abstentions and limitations. That evaluation is proposed, not performed.
