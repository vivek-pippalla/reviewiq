"""Deterministic, page-local chunks measured with the pinned MiniLM tokenizer."""

import os
import re
from dataclasses import dataclass
from functools import lru_cache
from typing import Any
from uuid import UUID, uuid5

from app.embeddings import MODEL_ID, REVISION

CHUNKER_VERSION = "minilm-page-220-overlap32-v1"


@dataclass(frozen=True)
class DocumentChunk:
    id: UUID
    document_id: UUID
    source_version: int
    filename: str
    page: int | None
    ordinal: int
    content: str
    char_start: int
    char_end: int
    token_count: int
    chunker_version: str = CHUNKER_VERSION


@lru_cache(maxsize=1)
def _tokenizer(process_id: int) -> Any:
    from transformers import AutoTokenizer

    # Transformers leaves this factory untyped; suppress only its call.
    return AutoTokenizer.from_pretrained(
        MODEL_ID, revision=REVISION, local_files_only=True, trust_remote_code=False
    )  # type: ignore[no-untyped-call]


def chunk_document(
    document_id: UUID, version: int, filename: str, pages: list[tuple[int | None, str]]
) -> list[DocumentChunk]:
    """Keep original source slices; overlap 32 source tokens within each page.

    Page boundaries start a fresh chunk, so overlap never misattributes pages.
    IDs depend on the immutable document/version, algorithm and chunk order.
    """
    if version < 1:
        raise ValueError("invalid_document_version")
    tokenizer = _tokenizer(os.getpid())
    special = tokenizer.num_special_tokens_to_add(pair=False)
    capacity = 220 - special
    chunks: list[DocumentChunk] = []
    for page, content in pages:
        offsets = tokenizer(
            content,
            add_special_tokens=False,
            return_offsets_mapping=True,
            truncation=False,
            verbose=False,
        )["offset_mapping"]
        start = 0
        while start < len(offsets):
            end = min(start + capacity, len(offsets))
            if end < len(offsets):
                for candidate in range(end, start + 200 - special - 1, -1):
                    if re.search(r"[.!?][\"')\]]*$", content[: offsets[candidate - 1][1]]):
                        end = candidate
                        break
            left = 0 if start == 0 else offsets[start][0]
            right = len(content) if end == len(offsets) else offsets[end][0]
            segment = content[left:right]
            count = len(tokenizer(segment, add_special_tokens=True)["input_ids"])
            # Retokenization at a wordpiece boundary can change the token count.
            while count > 256 and end > start + 32:
                end -= 1
                right = offsets[end][0]
                segment = content[left:right]
                count = len(tokenizer(segment, add_special_tokens=True)["input_ids"])
            if count > 256 or not segment.strip():
                raise ValueError("invalid_document_chunk")
            ordinal = len(chunks)
            chunks.append(
                DocumentChunk(
                    uuid5(document_id, f"{version}:{CHUNKER_VERSION}:{ordinal}"),
                    document_id,
                    version,
                    filename,
                    page,
                    ordinal,
                    segment,
                    left,
                    right,
                    count,
                )
            )
            if end == len(offsets):
                break
            start = end - 32
    return chunks
