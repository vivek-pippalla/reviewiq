import hashlib
import io
import json
import os
import pickle
import sys
import zipfile
from collections import OrderedDict, defaultdict
from pathlib import Path
from types import SimpleNamespace
from typing import Annotated
from unittest.mock import Mock, patch

import pytest
from fastapi import Depends
from fastapi.testclient import TestClient

from app.main import create_app
from app.routes import get_sentiment_service
from app.sentiment import (
    BILSTM_ARTIFACT_MODEL_SHA256,
    BILSTM_ARTIFACT_TOKENIZER_SHA256,
    BILSTM_MAX_LENGTH,
    BILSTM_VOCAB_SIZE,
    ArtifactTrustError,
    BiLSTMPredictor,
    SafeTokenizerUnpickler,
    absa_input_from_execution,
    clean_review_text,
    pad_sequences_post,
    resolve_overall_sentiment,
    verify_and_load_tokenizer,
    verify_keras_archive,
)
from app.sentiment import (
    ABSAAspectInput as AspectIn,
)
from app.sentiment import (
    ABSAEvidenceInput as EvidenceIn,
)
from app.sentiment import (
    ABSAInput as AbsaIn,
)
from app.sentiment import (
    BiLSTMPrediction as BilstmOut,
)
from app.sentiment import (
    OverallSentimentResult as OverallOut,
)
from app.sentiment import (
    OverallSentimentService as SentimentSvc,
)
from app.settings import Settings


def _make_keras_zip(
    path: Path,
    *,
    max_length: int = BILSTM_MAX_LENGTH,
    vocab_size: int = BILSTM_VOCAB_SIZE,
    extra_layer: dict[str, object] | None = None,
    output_activation: str = "sigmoid",
) -> str:
    layers: list[dict[str, object]] = [
        {
            "module": "keras.layers",
            "class_name": "InputLayer",
            "config": {"batch_shape": [None, max_length]},
        },
        {
            "module": "keras.layers",
            "class_name": "Embedding",
            "config": {"input_dim": vocab_size, "output_dim": 256},
        },
        {
            "module": "keras.layers",
            "class_name": "Bidirectional",
            "config": {
                "layer": {"module": "keras.layers", "class_name": "LSTM", "config": {}},
                "backward_layer": {"module": "keras.layers", "class_name": "LSTM", "config": {}},
            },
        },
    ]
    if extra_layer is not None:
        layers.append(extra_layer)
    layers.append(
        {
            "module": "keras.layers",
            "class_name": "Dense",
            "config": {"units": 1, "activation": output_activation},
        }
    )
    config = {
        "module": "keras",
        "class_name": "Sequential",
        "config": {"build_input_shape": [None, max_length], "layers": layers},
    }
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("metadata.json", json.dumps({"keras_version": "3.8.0"}))
        archive.writestr("config.json", json.dumps(config))
        archive.writestr("model.weights.h5", b"weights-placeholder")
    return hashlib.sha256(path.read_bytes()).hexdigest()


class Tokenizer:
    def __init__(self, num_words: int = 10000, oov_token: str = "<OOV>") -> None:
        self.num_words = num_words
        self.oov_token = oov_token
        self.word_counts: OrderedDict[str, int] = OrderedDict()
        self.index_docs: defaultdict[int, int] = defaultdict(int)

    def texts_to_sequences(self, texts: list[str]) -> list[list[int]]:
        vocab = {"good": 2, "bad": 3, "battery": 4}
        return [[vocab.get(word, 1) for word in text.split()] for text in texts]


def _install_fake_keras_tokenizer(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(Tokenizer, "__module__", "keras.src.legacy.preprocessing.text")
    fake_pkg = SimpleNamespace(Tokenizer=Tokenizer)
    monkeypatch.setitem(sys.modules, "keras", SimpleNamespace())
    monkeypatch.setitem(sys.modules, "keras.src", SimpleNamespace())
    monkeypatch.setitem(sys.modules, "keras.src.legacy", SimpleNamespace())
    monkeypatch.setitem(sys.modules, "keras.src.legacy.preprocessing", SimpleNamespace())
    monkeypatch.setitem(sys.modules, "keras.src.legacy.preprocessing.text", fake_pkg)


def test_trusted_keras_artifact_checks(tmp_path: Path) -> None:
    model_path = tmp_path / "model.keras"
    digest = _make_keras_zip(model_path)
    assert verify_keras_archive(model_path, digest) == digest

    with pytest.raises(ArtifactTrustError, match="bilstm_model_hash_mismatch"):
        verify_keras_archive(model_path, "0" * 64)

    bad_layer = tmp_path / "lambda.keras"
    bad_digest = _make_keras_zip(
        bad_layer,
        extra_layer={"module": "keras.layers", "class_name": "Lambda", "config": {}},
    )
    with pytest.raises(ArtifactTrustError, match="untrusted_keras_layer"):
        verify_keras_archive(bad_layer, bad_digest)

    legacy_150 = tmp_path / "len150.keras"
    d150 = _make_keras_zip(legacy_150, max_length=150)
    with pytest.raises(ArtifactTrustError, match="incompatible_model_input_length"):
        verify_keras_archive(legacy_150, d150)

    bad_vocab = tmp_path / "vocab500.keras"
    d_vocab = _make_keras_zip(bad_vocab, vocab_size=500)
    with pytest.raises(ArtifactTrustError, match="incompatible_model_vocab_size"):
        verify_keras_archive(bad_vocab, d_vocab)

    softmax_out = tmp_path / "softmax.keras"
    d_soft = _make_keras_zip(softmax_out, output_activation="softmax")
    with pytest.raises(ArtifactTrustError, match="incompatible_model_output_layer"):
        verify_keras_archive(softmax_out, d_soft)


def test_restricted_tokenizer_unpickler_blocks_code_execution(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _install_fake_keras_tokenizer(monkeypatch)
    tok = Tokenizer(num_words=10000, oov_token="<OOV>")
    tok_path = tmp_path / "tokenizer.pkl"
    tok_bytes = pickle.dumps(tok, protocol=5)
    tok_path.write_bytes(tok_bytes)
    tok_hash = hashlib.sha256(tok_bytes).hexdigest()

    loaded, actual_hash = verify_and_load_tokenizer(tok_path, tok_hash)
    assert actual_hash == tok_hash
    assert loaded.num_words == 10000

    class _Exploit:
        def __reduce__(self) -> tuple[object, tuple[str]]:
            return (os.system, ("echo pwned",))

    evil_bytes = pickle.dumps(_Exploit(), protocol=5)
    with pytest.raises(pickle.UnpicklingError, match="untrusted_pickle_global"):
        SafeTokenizerUnpickler(io.BytesIO(evil_bytes)).load()

    wrong_tok_path = tmp_path / "wrong_tok.pkl"
    wrong_bytes = pickle.dumps(Tokenizer(num_words=5000, oov_token="<UNK>"))
    wrong_tok_path.write_bytes(wrong_bytes)
    with pytest.raises(ArtifactTrustError, match="incompatible_tokenizer"):
        verify_and_load_tokenizer(wrong_tok_path, hashlib.sha256(wrong_bytes).hexdigest())


def test_preprocessing_and_sequence_length_consistency() -> None:
    assert clean_review_text("<br />Great!! Sound 10/10   ") == "great sound"
    assert clean_review_text("Battery's OK... <p>Works</p>") == "batterys ok works"

    padded = pad_sequences_post([[2, 4]], 320)
    assert len(padded[0]) == 320
    assert padded[0][:2] == [2, 4]
    assert all(tok == 0 for tok in padded[0][2:])

    long_seq = list(range(1, 401))
    truncated = pad_sequences_post([long_seq], 320)
    assert len(truncated[0]) == 320
    assert truncated[0] == list(range(1, 321))


def test_lazy_bilstm_predictor_contract_and_label_mapping(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _install_fake_keras_tokenizer(monkeypatch)
    model_path = tmp_path / "best_model.keras"
    model_hash = _make_keras_zip(model_path)
    tok_path = tmp_path / "tokenizer.pkl"
    tok_bytes = pickle.dumps(Tokenizer(), protocol=5)
    tok_path.write_bytes(tok_bytes)
    tok_hash = hashlib.sha256(tok_bytes).hexdigest()

    fake_model = Mock(return_value=[[0.91]])
    load_model_mock = Mock(return_value=fake_model)

    class _FakeArray:
        def __init__(self, data: object) -> None:
            self._data = data
            self.shape = (len(data), len(data[0])) if isinstance(data, list) else (1, 1)

        def __getitem__(self, idx: object) -> object:
            if isinstance(idx, tuple) and isinstance(self._data, list):
                return self._data[idx[0]][idx[1]]
            assert isinstance(idx, int) and isinstance(self._data, list)
            return self._data[idx]

    fake_np = SimpleNamespace(asarray=lambda data, dtype=None: _FakeArray(data))
    fake_tf = SimpleNamespace(
        config=SimpleNamespace(
            threading=SimpleNamespace(
                set_intra_op_parallelism_threads=lambda n: None,
                set_inter_op_parallelism_threads=lambda n: None,
            )
        ),
        keras=SimpleNamespace(models=SimpleNamespace(load_model=load_model_mock)),
    )

    def fake_import(name: str) -> object:
        if name == "numpy":
            return fake_np
        if name == "tensorflow":
            return fake_tf
        raise AssertionError(f"Unexpected import: {name}")

    monkeypatch.setattr("app.sentiment.importlib.import_module", fake_import)

    predictor = BiLSTMPredictor(
        model_path=model_path,
        tokenizer_path=tok_path,
        expected_model_sha256=model_hash,
        expected_tokenizer_sha256=tok_hash,
    )
    assert predictor._loaded is None

    pos = predictor.predict("Good battery!")
    assert pos.status == "succeeded"
    assert pos.native_label == "positive"
    assert pos.model_score == pytest.approx(0.91)
    assert pos.score_calibrated is False
    assert pos.sequence_length == 320
    assert pos.padding == "post"
    assert pos.truncating == "post"
    assert pos.model_artifact_hash == model_hash
    assert pos.tokenizer_artifact_hash == tok_hash
    assert fake_model.call_args.args[0].shape == (1, 320)

    # Boundary 0.5 -> positive; 0.23 -> negative (NOT neutral!)
    fake_model.return_value = [[0.5]]
    assert predictor.predict("Borderline").native_label == "positive"
    fake_model.return_value = [[0.23]]
    neg = predictor.predict("Sound clear battery short")
    assert neg.native_label == "negative"
    assert neg.model_score == pytest.approx(0.23)

    # Reused loaded model without reloading
    load_model_mock.assert_called_once()

    # Empty input fails safely without model call
    empty = predictor.predict("   ")
    assert empty.status == "failed"
    assert empty.error_code == "invalid_input"
    assert load_model_mock.call_count == 1


def _bilstm(label: str = "positive", score: float = 0.9) -> BilstmOut:
    return BilstmOut(
        status="succeeded",
        native_label=label,  # type: ignore[arg-type]
        model_score=score,
        model_artifact_hash=BILSTM_ARTIFACT_MODEL_SHA256,
        tokenizer_artifact_hash=BILSTM_ARTIFACT_TOKENIZER_SHA256,
    )


def _ev(polarity: str) -> EvidenceIn:
    return EvidenceIn(polarity=polarity, text="span", start_char=0, end_char=4)  # type: ignore[arg-type]


def test_deterministic_mixed_sentiment_decision_rules() -> None:
    # 1. Clearly positive
    res_pos = resolve_overall_sentiment(
        _bilstm("positive", 0.96),
        AbsaIn(
            aspects=(AspectIn(aspect="sound", sentiment="positive", evidence=(_ev("positive"),)),)
        ),
    )
    assert res_pos.resolved_label == "positive"
    assert res_pos.native_label == "positive"
    assert res_pos.model_score == pytest.approx(0.96)
    assert res_pos.score_calibrated is False
    assert res_pos.decision_rule == "bilstm_base_unipolar_absa"

    # 2. Clearly negative
    res_neg = resolve_overall_sentiment(
        _bilstm("negative", 0.04),
        AbsaIn(
            aspects=(AspectIn(aspect="zipper", sentiment="negative", evidence=(_ev("negative"),)),)
        ),
    )
    assert res_neg.resolved_label == "negative"
    assert res_neg.decision_rule == "bilstm_base_unipolar_absa"

    # 3. Dominant positive with minor negative evidence (3 pos vs 1 neg -> 0.25 < 0.35; 2 vs 1 -> 0.333 < 0.35)
    dom_pos_3_1 = resolve_overall_sentiment(
        _bilstm("positive", 0.88),
        AbsaIn(
            aspects=(
                AspectIn(aspect="sound", sentiment="positive", evidence=(_ev("positive"),)),
                AspectIn(aspect="fit", sentiment="positive", evidence=(_ev("positive"),)),
                AspectIn(aspect="build", sentiment="positive", evidence=(_ev("positive"),)),
                AspectIn(aspect="cable", sentiment="negative", evidence=(_ev("negative"),)),
            )
        ),
    )
    assert dom_pos_3_1.resolved_label == "positive"
    assert dom_pos_3_1.decision_rule == "bilstm_dominant_with_minor_opposing_evidence"
    assert dom_pos_3_1.absa.minority_evidence_share == pytest.approx(0.25)

    dom_pos_2_1 = resolve_overall_sentiment(
        _bilstm("positive", 0.82),
        AbsaIn(
            aspects=(
                AspectIn(aspect="sound", sentiment="positive", evidence=(_ev("positive"),)),
                AspectIn(aspect="fit", sentiment="positive", evidence=(_ev("positive"),)),
                AspectIn(aspect="cable", sentiment="negative", evidence=(_ev("negative"),)),
            )
        ),
    )
    assert dom_pos_2_1.resolved_label == "positive"

    # 4. Dominant negative with minor positive evidence (3 neg vs 1 pos -> 0.25 < 0.35)
    dom_neg = resolve_overall_sentiment(
        _bilstm("negative", 0.12),
        AbsaIn(
            aspects=(
                AspectIn(aspect="battery", sentiment="negative", evidence=(_ev("negative"),)),
                AspectIn(aspect="mic", sentiment="negative", evidence=(_ev("negative"),)),
                AspectIn(aspect="hinge", sentiment="negative", evidence=(_ev("negative"),)),
                AspectIn(aspect="packaging", sentiment="positive", evidence=(_ev("positive"),)),
            )
        ),
    )
    assert dom_neg.resolved_label == "negative"
    assert dom_neg.decision_rule == "bilstm_dominant_with_minor_opposing_evidence"

    # 5. Balanced 1:1 -> mixed
    balanced = resolve_overall_sentiment(
        _bilstm("negative", 0.23),
        AbsaIn(
            aspects=(
                AspectIn(aspect="sound", sentiment="positive", evidence=(_ev("positive"),)),
                AspectIn(aspect="battery", sentiment="negative", evidence=(_ev("negative"),)),
            )
        ),
    )
    assert balanced.resolved_label == "mixed"
    assert balanced.native_label == "negative"
    assert balanced.model_score == pytest.approx(0.23)
    assert balanced.decision_rule == "absa_substantial_opposing_evidence"
    assert balanced.absa.minority_evidence_share == pytest.approx(0.5)

    # 6. Substantial opposing 3:2 -> 0.40 >= 0.35 -> mixed
    substantial = resolve_overall_sentiment(
        _bilstm("positive", 0.61),
        AbsaIn(
            aspects=(
                AspectIn(aspect="screen", sentiment="positive", evidence=(_ev("positive"),)),
                AspectIn(aspect="camera", sentiment="positive", evidence=(_ev("positive"),)),
                AspectIn(aspect="build", sentiment="positive", evidence=(_ev("positive"),)),
                AspectIn(aspect="battery", sentiment="negative", evidence=(_ev("negative"),)),
                AspectIn(aspect="speaker", sentiment="negative", evidence=(_ev("negative"),)),
            )
        ),
    )
    assert substantial.resolved_label == "mixed"
    assert substantial.absa.minority_evidence_share == pytest.approx(0.4)

    # 7. Single mixed aspect (1 pos + 1 neg span) -> mixed
    single_mixed = resolve_overall_sentiment(
        _bilstm("negative", 0.41),
        AbsaIn(
            aspects=(
                AspectIn(
                    aspect="battery",
                    sentiment="mixed",
                    evidence=(_ev("positive"), _ev("negative")),
                ),
            )
        ),
    )
    assert single_mixed.resolved_label == "mixed"


def test_degradation_no_aspects_absa_failure_and_bilstm_unavailable() -> None:
    no_aspects = resolve_overall_sentiment(_bilstm("positive", 0.77), AbsaIn(aspects=()))
    assert no_aspects.resolved_label == "positive"
    assert no_aspects.decision_rule == "bilstm_only_no_aspects"

    neutral_only = resolve_overall_sentiment(
        _bilstm("negative", 0.31),
        AbsaIn(
            aspects=(
                AspectIn(aspect="price", sentiment="neutral", evidence=(_ev("neutral"),)),
                AspectIn(aspect="size", sentiment="unknown", evidence=(_ev("unknown"),)),
            )
        ),
    )
    assert neutral_only.resolved_label == "negative"
    assert neutral_only.decision_rule == "bilstm_only_non_polar_aspects"

    absa_down = resolve_overall_sentiment(
        _bilstm("positive", 0.85),
        AbsaIn(status="failed", error_code="URLError"),
    )
    assert absa_down.resolved_label == "positive"
    assert absa_down.decision_rule == "bilstm_fallback_absa_unavailable"
    assert absa_down.absa.error_code == "URLError"

    bilstm_down = resolve_overall_sentiment(
        BilstmOut(status="unavailable", error_code="bilstm_model_unavailable"),
        AbsaIn(
            aspects=(AspectIn(aspect="sound", sentiment="positive", evidence=(_ev("positive"),)),)
        ),
    )
    assert bilstm_down.status == "unavailable"
    assert bilstm_down.resolved_label is None
    assert bilstm_down.native_label is None
    assert bilstm_down.model_score is None
    assert bilstm_down.decision_rule == "bilstm_unavailable"
    assert bilstm_down.bilstm.error_code == "bilstm_model_unavailable"


def test_absa_execution_adapter_and_fastapi_integration(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("REVIEWIQ_POSTGRES_PASSWORD", "test-secret-value")
    settings = Settings()
    assert settings.bilstm_max_length == 320
    assert settings.bilstm_expected_model_sha256 == BILSTM_ARTIFACT_MODEL_SHA256
    assert settings.bilstm_expected_tokenizer_sha256 == BILSTM_ARTIFACT_TOKENIZER_SHA256

    execution = SimpleNamespace(
        status="succeeded",
        fallback_reason="URLError",
        pipeline_version="absa-provider-2",
        attempts=(SimpleNamespace(provider="transformers"),),
        result=SimpleNamespace(
            status="succeeded",
            model_id="yangheng/deberta-v3-base-absa-v1.1",
            pipeline_version="absa-spacy-deberta-v6-experimental",
            aspects=(
                SimpleNamespace(
                    aspect="battery",
                    sentiment="mixed",
                    evidence=(
                        SimpleNamespace(
                            polarity="positive", text="Battery lasts", start_char=0, end_char=13
                        ),
                        SimpleNamespace(
                            polarity="negative", text="dies outdoors", start_char=18, end_char=31
                        ),
                    ),
                ),
            ),
        ),
    )
    adapted = absa_input_from_execution(execution)
    assert adapted.model_id == "yangheng/deberta-v3-base-absa-v1.1"
    assert adapted.fallback_reason == "URLError"
    assert len(adapted.aspects[0].evidence) == 2

    app = create_app(settings)

    @app.get("/_test/sentiment", response_model=OverallOut)
    def _probe(
        svc: Annotated[SentimentSvc, Depends(get_sentiment_service)],
    ) -> OverallOut:
        return svc.analyze("Battery lasts but dies outdoors", absa_input=execution)

    with (
        TestClient(app) as client,
        patch("app.main.postgres_ready", return_value=True),
        patch("app.main.redis_ready", return_value=True),
    ):
        assert isinstance(app.state.sentiment_service, SentimentSvc)
        app.state.sentiment_service = SentimentSvc(
            predictor=lambda _text: _bilstm("negative", 0.28),
        )
        live = client.get("/health/live")
        assert live.status_code == 200 and live.json() == {"status": "ok"}

        probe = client.get("/_test/sentiment")
        assert probe.status_code == 200
        payload = probe.json()
        assert payload["status"] == "succeeded"
        assert payload["resolved_label"] == "mixed"
        assert payload["native_label"] == "negative"
        assert payload["model_score"] == pytest.approx(0.28)
        assert payload["score_calibrated"] is False
        assert payload["absa"]["fallback_reason"] == "URLError"
        assert payload["absa"]["model_id"] == "yangheng/deberta-v3-base-absa-v1.1"
