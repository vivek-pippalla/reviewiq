import pytest

from app.embeddings import embed, validate_embedding


@pytest.mark.parametrize("vector", [[1.0] * 383, [1.0] * 385, [float("nan")] * 384, [0.0] * 384])
def test_invalid_vectors_are_rejected(vector: list[float]) -> None:
    with pytest.raises(ValueError):
        validate_embedding(vector)


def test_empty_batch_does_not_load_model() -> None:
    assert embed([]) == []


def test_bounded_inputs() -> None:
    with pytest.raises(ValueError):
        embed([" "])
    with pytest.raises(ValueError):
        embed(["review"] * 33)
