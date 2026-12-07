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
| Review explanations | Index eligible enriched reviews separately from import. Retrieve within product, date and version scope. Prepare exact aspect evidence where applicable. Qwen2.5:3b chooses representative excerpts or abstains. Python checks group membership and renders stored labels. SQL remains the authority for aggregates. [intelligence.py](../../backend/app/intelligence.py) · [review_evidence.py](../../backend/app/review_evidence.py) |
| Knowledge answers | Extract supported files, chunk by source page with token bounds and overlap, embed and require approval. Filter current approved versions and applicable scope. Qwen3.5:2b answers with validated citation membership. [document_chunks.py](../../backend/app/document_chunks.py) · [knowledge.py](../../backend/app/knowledge.py) |
| Support drafts | Deterministic classification and policy/order guards constrain approved passages supplied to Qwen2.5:3b. Exact passage checks supplement citation membership, with human approval tied to the current revision. [support.py](../../backend/app/support.py) |

**Measuring retrieval.** Recall@k = relevant hits in top k / all relevant items. Reciprocal rank is `1/rank` of the first relevant item within the cutoff, or zero if absent. MRR averages queries. A relevant set of two with one hit at rank 3 gives recall 0.5 and reciprocal rank ⅓. The frozen four-query, ten-review benchmark reported vector and union 1.00/1.00 and FTS 0.25/0.25, for Recall@5/MRR@10. These are fixture observations. [Benchmark](../development/PHASE6_RETRIEVAL_BENCHMARK.md)

**Interview question:** Can citations guarantee semantic support? ID checks establish evidence membership. Exact passage checks establish text provenance. Neither guarantees that a selected passage applies to the customer’s situation. Missing evidence or invalid output can route to abstention, extractive evidence or manual handling depending on the workflow.
