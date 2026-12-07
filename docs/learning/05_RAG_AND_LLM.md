# Retrieval and grounded generation

RAG supplies relevant evidence at inference time. Model weights stay fixed. ReviewIQ stores scoped search representations near relational metadata so product, pipeline and approval rules can govern candidate selection. [Architecture](../architecture/ARCHITECTURE.md) · [Retrieval code](../../backend/app/review_retrieval.py)

**Representation and ranking.** For contextual token vectors `h_i` and attention mask `m_i`, masked pooling computes `p = Σ(m_i h_i)/Σm_i`; normalization returns `p/||p||₂`. For nonzero vectors, cosine is `a·b/(||a||₂||b||₂)`. With `a=(1,0)` and `b=(1,1)`, similarity is `1/√2`. PostgreSQL `<=>` sorts by cosine distance. English FTS normalizes terms and ranks matching text with `ts_rank_cd`. The vector-first deduplicated union retains each ID once. A learned reranker or reciprocal rank fusion would need separate evaluation. [embeddings.py](../../backend/app/embeddings.py) · [review_retrieval.py](../../backend/app/review_retrieval.py)

Actual pooling excerpt from [embed](../../backend/app/embeddings.py):

```python
hidden = model(**tokens).last_hidden_state
mask = tokens["attention_mask"].unsqueeze(-1).to(hidden.dtype)
pooled = (hidden * mask).sum(1) / mask.sum(1).clamp(min=1e-9)
vectors = torch.nn.functional.normalize(pooled, p=2, dim=1).tolist()
```

| Path | Source selection and validation |
| --- | --- |
| Review explanations | Index reviews separately from import; retrieval applies enrichment pipeline/result scope. Retrieve within product, date and version scope. Prepare exact aspect evidence where applicable. Qwen2.5:3b chooses representative excerpts or abstains. Python checks group membership and renders stored labels. SQL remains the authority for aggregates. [intelligence.py](../../backend/app/intelligence.py) · [review_evidence.py](../../backend/app/review_evidence.py) |
| Knowledge answers | Extract supported files, chunk by source page with token bounds and overlap, embed and require approval. Filter current approved versions and applicable scope. Qwen3.5:2b answers with validated citation membership. [document_chunks.py](../../backend/app/document_chunks.py) · [knowledge.py](../../backend/app/knowledge.py) |
| Support drafts | Deterministic classification and policy/order guards constrain approved passages supplied to Qwen2.5:3b. Exact passage checks supplement citation membership, with human approval tied to the current revision. [support.py](../../backend/app/support.py) |

**Measuring retrieval.** Recall@k = relevant hits in top k / all relevant items. Reciprocal rank is `1/rank` of the first relevant item within the cutoff, or zero if absent. MRR averages queries. A relevant set of two with one hit at rank 3 gives recall 0.5 and reciprocal rank ⅓. The frozen four-query, ten-review benchmark reported vector and union 1.00/1.00 and FTS 0.25/0.25, for Recall@5/MRR@10. These are fixture observations. [Benchmark](../development/PHASE6_RETRIEVAL_BENCHMARK.md)

**Interview question:** Can citations guarantee semantic support? ID checks establish evidence membership. Exact passage checks establish text provenance. Neither guarantees that a selected passage applies to the customer’s situation. Missing evidence or invalid output can route to abstention, extractive evidence or manual handling depending on the workflow.

## Worked retrieval pipeline

A token embedding represents one contextual token; a sentence embedding reduces a sequence. With vectors `[(2,0),(0,2),(100,100)]` and mask `[1,1,0]`, masked sum is `(2,2)`, mean `(1,1)` and normalized result `(0.7071,0.7071)`. Query `(1,0)` has cosine 0.7071. Padding must contribute nothing. See the verified pooling excerpt above; zero or nonfinite vectors are rejected by the adapter.

`document_chunks.chunk_document` targets 200–220 tokens with 32-token within-page overlap and a 256-token hard limit. It keeps source slices and deterministic IDs. `review_retrieval.index_reviews` embeds review chunks, averages their vectors and normalizes again. Index creation can precede enrichment; retrieval's pipeline/result scope determines usable evidence. Indexing is not an NLP completion flag.

PostgreSQL stores English `tsvector` data and uses `websearch_to_tsquery` plus `ts_rank_cd` for lexical matching/ranking. GIN supports text lookup; pgvector HNSW organizes nearby vectors for approximate search using cosine distance `<=>`. Approximation can miss neighbors. Neither index existence nor similarity proves support for a claim.

Actual union example: vector `[A,B]`, lexical `[B,C]` produces `[A,B,C]`, not `[B,A,C]`. Insertion order is vector-first; duplicates gain rank/path metadata, not a fused score. Each path retrieves up to top_k, so the union can contain twice top_k. See [knowledge.retrieve](../../backend/app/knowledge.py) and [retrieve_reviews](../../backend/app/review_retrieval.py). Embedding failure does not automatically switch to lexical-only retrieval. RRF would reward agreement differently but is not implemented.

Document retrieval filters approved, ready, nonretired versions by dates, category, product/global scope and embedding version. A productless query sees global documents. Hits are persisted before generation. Knowledge prompts include excerpts and citation IDs as untrusted data. `validate_answer` requires bounded nonempty text and allowed IDs for an answered response; abstention requires empty answer and citations. A valid ID cannot prove semantic entailment.

Review explanations instead prepare aspect/overall evidence groups, ask Qwen to select permitted excerpts and render stored labels in Python. Failure preserves SQL and separately exposes extractive evidence. Support adds exact-passage and order guards. These contracts should not be confused with free-text knowledge answers.

Worked evaluation: relevant `{B,C}`, union `[A,B,C]` gives Recall@2=1/2, RR=1/2 and Recall@3=1. Citation D must fail; citation B can still misinterpret B. Exercise: add a query with no relevant hit; its reciprocal rank is zero, reducing two-query MRR to 0.25. Frozen synthetic rankings and phrase coverage do not measure general factual quality. Exact search is a useful small-data reference; larger models/reranking require independent evaluation.
