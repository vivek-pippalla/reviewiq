"""Pinned MiniLM CPU embeddings shared by document and query indexing."""

import math
import os
from functools import lru_cache
from typing import Any

MODEL_ID = "sentence-transformers/all-MiniLM-L6-v2"
REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
DIMENSION = 384
VERSION = f"{MODEL_ID}@{REVISION}:mean-l2-v1"


def validate_embedding(vector: list[float]) -> list[float]:
    """Validate before passing a vector to PostgreSQL."""
    if len(vector) != DIMENSION or not all(math.isfinite(value) for value in vector):
        raise ValueError("invalid_embedding_dimension_or_value")
    if not any(vector):
        raise ValueError("empty_embedding")
    return vector


@lru_cache(maxsize=1)
def _load(process_id: int) -> tuple[Any, Any]:
    from transformers import AutoModel, AutoTokenizer

    # Transformers leaves this factory untyped; suppress only its call.
    tokenizer = AutoTokenizer.from_pretrained(
        MODEL_ID, revision=REVISION, local_files_only=True, trust_remote_code=False
    )  # type: ignore[no-untyped-call]
    model = (
        AutoModel.from_pretrained(
            MODEL_ID, revision=REVISION, local_files_only=True, trust_remote_code=False
        )
        .to("cpu")
        .eval()
    )
    if model.config.hidden_size != DIMENSION:
        raise ValueError("embedding_model_dimension_mismatch")
    return tokenizer, model


def embed(texts: list[str]) -> list[list[float]]:
    """Mean-pool masked tokens and L2 normalize, identically for queries/documents.

    Inputs exceeding the checkpoint's 256-token sentence limit are rejected;
    callers must chunk documents rather than silently discard source content.
    """
    if not texts:
        return []
    if len(texts) > 32 or any(not value.strip() or len(value) > 16000 for value in texts):
        raise ValueError("embedding_input_limit")
    import torch  # type: ignore[import-not-found]

    tokenizer, model = _load(os.getpid())
    tokens = tokenizer(texts, padding=True, truncation=False, return_tensors="pt")
    if tokens["input_ids"].shape[1] > 256:
        raise ValueError("embedding_token_limit")
    with torch.inference_mode():
        hidden = model(**tokens).last_hidden_state
        mask = tokens["attention_mask"].unsqueeze(-1).to(hidden.dtype)
        pooled = (hidden * mask).sum(1) / mask.sum(1).clamp(min=1e-9)
        vectors = torch.nn.functional.normalize(pooled, p=2, dim=1).tolist()
    return [validate_embedding(vector) for vector in vectors]
