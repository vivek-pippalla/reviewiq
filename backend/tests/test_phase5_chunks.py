import os
from uuid import UUID

from app.document_chunks import _tokenizer, chunk_document

IDENTITY = UUID("00000000-0000-0000-0000-000000000005")


def test_long_document_boundaries_overlap_and_coverage() -> None:
    source = "battery " * 2000
    chunks = chunk_document(IDENTITY, 1, "policy.txt", [(None, source)])
    tokenizer = _tokenizer(os.getpid())
    assert len(chunks) > 9
    assert chunks[0].char_start == 0
    assert chunks[-1].char_end == len(source)
    for index, chunk in enumerate(chunks):
        assert chunk.ordinal == index
        assert chunk.content == source[chunk.char_start : chunk.char_end]
        assert chunk.token_count == len(tokenizer(chunk.content)["input_ids"])
        assert chunk.token_count <= 256
        if index:
            previous = chunks[index - 1]
            overlap = source[chunk.char_start : previous.char_end]
            assert len(tokenizer(overlap, add_special_tokens=False)["input_ids"]) == 32
            assert chunk.char_start < previous.char_end
    assert chunks == chunk_document(IDENTITY, 1, "policy.txt", [(None, source)])


def test_pages_identity_and_source_version() -> None:
    pages = [(1, "First page."), (2, "Second page."), (3, " ")]
    chunks = chunk_document(IDENTITY, 2, "manual.pdf", pages)
    assert [chunk.page for chunk in chunks] == [1, 2]
    assert all(chunk.document_id == IDENTITY and chunk.source_version == 2 for chunk in chunks)
    assert all(chunk.filename == "manual.pdf" for chunk in chunks)
    assert chunks[0].id != chunk_document(IDENTITY, 3, "manual.pdf", pages)[0].id


def test_sentence_boundary_and_special_tokens() -> None:
    source = "battery " * 200 + ". " + "support " * 100
    chunks = chunk_document(IDENTITY, 1, "policy.txt", [(None, source)])
    assert chunks[0].content.rstrip().endswith(".")
    assert 200 <= chunks[0].token_count <= 220


def test_wordpieces_and_unicode_stay_bounded() -> None:
    source = "antidisestablishmentarianism café 中文 😀. " * 250
    chunks = chunk_document(IDENTITY, 1, "policy.txt", [(None, source)])
    assert chunks[-1].char_end == len(source)
    assert all(chunk.token_count <= 256 for chunk in chunks)
