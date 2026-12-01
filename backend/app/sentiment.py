"""P4B overall sentiment contract: binary BiLSTM inference and deterministic ABSA mixer."""

from __future__ import annotations

import hashlib
import importlib
import json
import math
import os
import pickle
import re
import threading
import zipfile
from collections.abc import Callable, Sequence
from pathlib import Path
from time import perf_counter
from typing import Any, Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field

BILSTM_PIPELINE_VERSION = "overall-bilstm-absa-1"
BILSTM_MODEL_NAME = "legacy-bilstm-v1"
BILSTM_ARTIFACT_MODEL_SHA256 = "eebc71150f98e0d7384004e0f5bf2be7bede584f2418931a256c7a3ba2d70e54"
BILSTM_ARTIFACT_TOKENIZER_SHA256 = (
    "87f8d24de055975081c427a2d298914fb3727abc702145627720d163efa190aa"
)
BILSTM_MAX_LENGTH = 320
BILSTM_VOCAB_SIZE = 10000
BILSTM_OOV_TOKEN = "<OOV>"
BILSTM_POSITIVE_THRESHOLD = 0.5
MIXED_MINORITY_SHARE_THRESHOLD = 0.35
MIXED_RULE_VERSION = "evidence-balance-v1"

ALLOWED_KERAS_LAYERS = frozenset(
    {
        "InputLayer",
        "Embedding",
        "Bidirectional",
        "LSTM",
        "BatchNormalization",
        "Dropout",
        "Dense",
    }
)
ALLOWED_PICKLE_GLOBALS = frozenset(
    {
        ("keras.src.legacy.preprocessing.text", "Tokenizer"),
        ("collections", "OrderedDict"),
        ("collections", "defaultdict"),
        ("builtins", "int"),
    }
)

_HTML_TAG_RE = re.compile(r"<.*?>")
_NON_ALPHA_RE = re.compile(r"[^a-zA-Z\s]")

BinaryPolarity = Literal["positive", "negative"]
OverallSentimentLabel = Literal["positive", "negative", "mixed"]
AspectSentiment = Literal["positive", "negative", "neutral", "mixed", "unknown"]
EvidencePolarity = Literal["positive", "negative", "neutral", "unknown"]
ComponentStatus = Literal["succeeded", "partial", "unavailable", "failed"]


class SentimentSettingsProtocol(Protocol):
    """Structural settings contract for BiLSTM artifact paths and policy thresholds."""

    bilstm_model_path: Path | None
    bilstm_tokenizer_path: Path | None
    bilstm_expected_model_sha256: str
    bilstm_expected_tokenizer_sha256: str
    bilstm_max_length: int
    bilstm_positive_threshold: float
    bilstm_mixed_minority_share: float
    bilstm_cpu_threads: int


class SentimentError(RuntimeError):
    """Sanitized P4B error code; never carries raw customer text or local paths."""


class ArtifactTrustError(SentimentError):
    """Raised when BiLSTM model or tokenizer artifacts fail safety or compatibility checks."""


def _default_label_mapping() -> dict[int, BinaryPolarity]:
    return {0: "negative", 1: "positive"}


class BiLSTMContract(BaseModel):
    """Verified preprocessing and label contract matching training notebook and Keras archive."""

    model_config = ConfigDict(frozen=True)

    max_length: int = BILSTM_MAX_LENGTH
    vocab_size: int = BILSTM_VOCAB_SIZE
    oov_token: str = BILSTM_OOV_TOKEN
    padding: Literal["post"] = "post"
    truncating: Literal["post"] = "post"
    positive_threshold: float = BILSTM_POSITIVE_THRESHOLD
    label_mapping: dict[int, BinaryPolarity] = Field(default_factory=_default_label_mapping)
    score_semantics: Literal["uncalibrated_sigmoid"] = "uncalibrated_sigmoid"


class BiLSTMPrediction(BaseModel):
    """Raw binary BiLSTM prediction and provenance; never stores learned neutral."""

    model_config = ConfigDict(frozen=True)

    status: Literal["succeeded", "unavailable", "failed"]
    native_label: BinaryPolarity | None = None
    model_score: float | None = Field(default=None, ge=0.0, le=1.0)
    score_calibrated: Literal[False] = False
    model_name: str = BILSTM_MODEL_NAME
    model_artifact_hash: str | None = None
    tokenizer_artifact_hash: str | None = None
    sequence_length: int = BILSTM_MAX_LENGTH
    padding: Literal["post"] = "post"
    truncating: Literal["post"] = "post"
    latency_ms: float | None = None
    error_code: str | None = None


class ABSAEvidenceInput(BaseModel):
    """Normalized aspect evidence span consumed by the overall mixed resolver."""

    model_config = ConfigDict(frozen=True)

    polarity: EvidencePolarity
    text: str = ""
    start_char: int | None = None
    end_char: int | None = None


class ABSAAspectInput(BaseModel):
    """Normalized aspect finding consumed by the overall mixed resolver."""

    model_config = ConfigDict(frozen=True)

    aspect: str
    sentiment: AspectSentiment
    evidence: tuple[ABSAEvidenceInput, ...] = ()


class ABSAInput(BaseModel):
    """Independent ABSA input passed into the P4B resolver."""

    model_config = ConfigDict(frozen=True)

    status: ComponentStatus = "succeeded"
    aspects: tuple[ABSAAspectInput, ...] = ()
    model_id: str | None = None
    pipeline_version: str | None = None
    fallback_reason: str | None = None
    error_code: str | None = None


class ABSAEvidenceBalance(BaseModel):
    """Deterministic evidence-balance metrics recorded in decision provenance."""

    model_config = ConfigDict(frozen=True)

    status: ComponentStatus
    total_aspects: int = 0
    positive_aspects: int = 0
    negative_aspects: int = 0
    mixed_aspects: int = 0
    neutral_aspects: int = 0
    unknown_aspects: int = 0
    positive_evidence_count: int = 0
    negative_evidence_count: int = 0
    total_polar_evidence: int = 0
    minority_evidence_share: float | None = None
    model_id: str | None = None
    pipeline_version: str | None = None
    fallback_reason: str | None = None
    error_code: str | None = None


class OverallSentimentResult(BaseModel):
    """Combined overall sentiment result keeping BiLSTM, ABSA, and resolved labels distinct."""

    model_config = ConfigDict(frozen=True)

    status: Literal["succeeded", "unavailable"]
    resolved_label: OverallSentimentLabel | None = None
    native_label: BinaryPolarity | None = None
    model_score: float | None = Field(default=None, ge=0.0, le=1.0)
    score_calibrated: Literal[False] = False
    decision_rule: str
    decision_rule_version: str = MIXED_RULE_VERSION
    pipeline_version: str = BILSTM_PIPELINE_VERSION
    bilstm: BiLSTMPrediction
    absa: ABSAEvidenceBalance


def clean_review_text(text: str) -> str:
    """Apply the exact BiLSTM training normalization: strip HTML, keep ASCII letters, lowercase."""
    cleaned = _HTML_TAG_RE.sub("", text)
    cleaned = _NON_ALPHA_RE.sub("", cleaned)
    return cleaned.lower().strip()


def pad_sequences_post(sequences: Sequence[Sequence[int]], max_length: int) -> list[list[int]]:
    """Apply deterministic post-truncation and post-padding matching Keras pad_sequences."""
    if max_length < 1:
        raise ValueError("max_length must be positive")
    rows: list[list[int]] = []
    for seq in sequences:
        truncated = [int(token) for token in seq[:max_length]]
        if len(truncated) < max_length:
            truncated.extend([0] * (max_length - len(truncated)))
        rows.append(truncated)
    return rows


def sha256_file(path: Path) -> str:
    """Compute hex SHA-256 of a local artifact file without loading it as code."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _verify_hash(path: Path, expected_sha256: str | None, code_prefix: str) -> str:
    actual = sha256_file(path)
    if expected_sha256:
        if actual.lower() != expected_sha256.strip().lower():
            raise ArtifactTrustError(f"{code_prefix}_hash_mismatch")
    return actual


def _check_keras_layer(layer: Any) -> None:
    if not isinstance(layer, dict):
        raise ArtifactTrustError("untrusted_keras_artifact")
    module = layer.get("module")
    class_name = layer.get("class_name")
    if (
        not isinstance(module, str)
        or not module.startswith("keras.")
        or class_name not in ALLOWED_KERAS_LAYERS
    ):
        raise ArtifactTrustError("untrusted_keras_layer")
    if class_name == "Bidirectional":
        layer_cfg = layer.get("config")
        if not isinstance(layer_cfg, dict):
            raise ArtifactTrustError("untrusted_keras_artifact")
        for branch_key in ("layer", "backward_layer"):
            branch = layer_cfg.get(branch_key)
            if branch is not None:
                _check_keras_layer(branch)


def verify_keras_archive(
    path: Path,
    expected_sha256: str | None = BILSTM_ARTIFACT_MODEL_SHA256,
    *,
    expected_max_length: int = BILSTM_MAX_LENGTH,
    expected_vocab_size: int = BILSTM_VOCAB_SIZE,
) -> str:
    """Verify `.keras` archive trust, layer allowlist, SHA-256, and 320-token binary architecture."""
    if not path.is_file() or path.suffix.lower() != ".keras":
        raise ArtifactTrustError("bilstm_model_unavailable")
    actual_hash = _verify_hash(path, expected_sha256, "bilstm_model")
    if not zipfile.is_zipfile(path):
        raise ArtifactTrustError("untrusted_keras_artifact")
    try:
        with zipfile.ZipFile(path, "r") as archive:
            names = set(archive.namelist())
            if not {"config.json", "metadata.json", "model.weights.h5"}.issubset(names):
                raise ArtifactTrustError("untrusted_keras_artifact")
            config = json.loads(archive.read("config.json").decode("utf-8"))
    except ArtifactTrustError:
        raise
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, zipfile.BadZipFile) as exc:
        raise ArtifactTrustError("untrusted_keras_artifact") from exc

    if config.get("module") != "keras" or config.get("class_name") != "Sequential":
        raise ArtifactTrustError("incompatible_model_architecture")
    seq_cfg = config.get("config")
    layers = seq_cfg.get("layers") if isinstance(seq_cfg, dict) else None
    if not isinstance(layers, list) or not layers:
        raise ArtifactTrustError("incompatible_model_architecture")

    for layer in layers:
        _check_keras_layer(layer)

    build_shape = seq_cfg.get("build_input_shape") if isinstance(seq_cfg, dict) else None
    if build_shape != [None, expected_max_length]:
        raise ArtifactTrustError("incompatible_model_input_length")

    embedding_layers = [layer for layer in layers if layer.get("class_name") == "Embedding"]
    if not embedding_layers:
        raise ArtifactTrustError("incompatible_model_architecture")
    emb_cfg = embedding_layers[0].get("config", {})
    if emb_cfg.get("input_dim") != expected_vocab_size:
        raise ArtifactTrustError("incompatible_model_vocab_size")

    final_cfg = layers[-1].get("config", {})
    if (
        layers[-1].get("class_name") != "Dense"
        or final_cfg.get("units") != 1
        or final_cfg.get("activation") != "sigmoid"
    ):
        raise ArtifactTrustError("incompatible_model_output_layer")

    return actual_hash


class SafeTokenizerUnpickler(pickle.Unpickler):
    """Restricted unpickler permitting only the verified Keras Tokenizer class graph."""

    def find_class(self, module: str, name: str) -> Any:
        if (module, name) not in ALLOWED_PICKLE_GLOBALS:
            raise pickle.UnpicklingError("untrusted_pickle_global")
        return super().find_class(module, name)


def verify_and_load_tokenizer(
    path: Path,
    expected_sha256: str | None = BILSTM_ARTIFACT_TOKENIZER_SHA256,
    *,
    expected_vocab_size: int = BILSTM_VOCAB_SIZE,
    expected_oov_token: str = BILSTM_OOV_TOKEN,
) -> tuple[Any, str]:
    """Verify SHA-256 and safely deserialize tokenizer via RestrictedUnpickler."""
    if not path.is_file() or path.suffix.lower() != ".pkl":
        raise ArtifactTrustError("bilstm_tokenizer_unavailable")
    actual_hash = _verify_hash(path, expected_sha256, "bilstm_tokenizer")
    try:
        with path.open("rb") as handle:
            tokenizer = SafeTokenizerUnpickler(handle).load()
    except (pickle.UnpicklingError, EOFError, AttributeError, ImportError, ValueError) as exc:
        raise ArtifactTrustError("untrusted_tokenizer_pickle") from exc

    if (
        getattr(tokenizer, "num_words", None) != expected_vocab_size
        or getattr(tokenizer, "oov_token", None) != expected_oov_token
        or not callable(getattr(tokenizer, "texts_to_sequences", None))
    ):
        raise ArtifactTrustError("incompatible_tokenizer")

    return tokenizer, actual_hash


def _default_artifact_path(filename: str) -> Path:
    cwd_path = Path(filename)
    if cwd_path.is_file():
        return cwd_path
    return Path(__file__).resolve().parents[2] / filename


class BiLSTMPredictor:
    """Lazy, thread-safe CPU predictor enforcing the verified 320-token binary BiLSTM contract."""

    def __init__(
        self,
        model_path: Path | None = None,
        tokenizer_path: Path | None = None,
        *,
        expected_model_sha256: str | None = BILSTM_ARTIFACT_MODEL_SHA256,
        expected_tokenizer_sha256: str | None = BILSTM_ARTIFACT_TOKENIZER_SHA256,
        max_length: int = BILSTM_MAX_LENGTH,
        positive_threshold: float = BILSTM_POSITIVE_THRESHOLD,
        cpu_threads: int = 2,
    ) -> None:
        self.model_path = model_path
        self.tokenizer_path = tokenizer_path
        self.expected_model_sha256 = expected_model_sha256
        self.expected_tokenizer_sha256 = expected_tokenizer_sha256
        self.contract = BiLSTMContract(
            max_length=max_length,
            positive_threshold=positive_threshold,
        )
        self.cpu_threads = cpu_threads
        self._lock = threading.RLock()
        self._loaded: tuple[Any, Any, Any, str, str] | None = None

    @classmethod
    def from_settings(cls, settings: SentimentSettingsProtocol) -> BiLSTMPredictor:
        return cls(
            model_path=settings.bilstm_model_path,
            tokenizer_path=settings.bilstm_tokenizer_path,
            expected_model_sha256=settings.bilstm_expected_model_sha256,
            expected_tokenizer_sha256=settings.bilstm_expected_tokenizer_sha256,
            max_length=settings.bilstm_max_length,
            positive_threshold=settings.bilstm_positive_threshold,
            cpu_threads=settings.bilstm_cpu_threads,
        )

    def _resolved_paths(self) -> tuple[Path, Path]:
        model_path = (
            self.model_path
            if self.model_path is not None
            else _default_artifact_path("best_model.keras")
        )
        tokenizer_path = (
            self.tokenizer_path
            if self.tokenizer_path is not None
            else _default_artifact_path("tokenizer.pkl")
        )
        return model_path, tokenizer_path

    def _load(self) -> tuple[Any, Any, Any, str, str]:
        with self._lock:
            if self._loaded is not None:
                return self._loaded
            model_path, tokenizer_path = self._resolved_paths()
            model_hash = verify_keras_archive(
                model_path,
                self.expected_model_sha256,
                expected_max_length=self.contract.max_length,
                expected_vocab_size=self.contract.vocab_size,
            )
            tokenizer, tokenizer_hash = verify_and_load_tokenizer(
                tokenizer_path,
                self.expected_tokenizer_sha256,
                expected_vocab_size=self.contract.vocab_size,
                expected_oov_token=self.contract.oov_token,
            )
            os.environ.setdefault("TF_ENABLE_ONEDNN_OPTS", "0")
            os.environ.setdefault("CUDA_VISIBLE_DEVICES", "-1")
            try:
                np_mod = importlib.import_module("numpy")
                tf_mod = importlib.import_module("tensorflow")
            except ImportError as exc:
                raise SentimentError("bilstm_runtime_unavailable") from exc
            try:
                tf_mod.config.threading.set_intra_op_parallelism_threads(self.cpu_threads)
                tf_mod.config.threading.set_inter_op_parallelism_threads(1)
            except RuntimeError:
                pass
            model = tf_mod.keras.models.load_model(str(model_path), compile=False)
            self._loaded = (tokenizer, model, np_mod, model_hash, tokenizer_hash)
            return self._loaded

    def _score(self, text: str) -> tuple[float, str, str]:
        tokenizer, model, np_mod, model_hash, tokenizer_hash = self._load()
        cleaned = clean_review_text(text)
        sequences = tokenizer.texts_to_sequences([cleaned])
        padded = pad_sequences_post(sequences, self.contract.max_length)
        batch = np_mod.asarray(padded, dtype="int32")
        raw_output = model(batch, training=False)
        raw_score = float(np_mod.asarray(raw_output, dtype="float64")[0, 0])
        if not math.isfinite(raw_score):
            raise SentimentError("bilstm_non_finite_score")
        raw_score = max(0.0, min(1.0, raw_score))
        return raw_score, model_hash, tokenizer_hash

    def __call__(self, text: str) -> BiLSTMPrediction:
        return self.predict(text)

    def predict(self, text: str) -> BiLSTMPrediction:
        """Predict raw binary polarity (`positive`/`negative`) and uncalibrated sigmoid score."""
        if not isinstance(text, str) or not text.strip():
            return BiLSTMPrediction(
                status="failed",
                sequence_length=self.contract.max_length,
                error_code="invalid_input",
            )
        start = perf_counter()
        try:
            with self._lock:
                score, model_hash, tokenizer_hash = self._score(text)
        except SentimentError as exc:
            return BiLSTMPrediction(
                status="unavailable",
                sequence_length=self.contract.max_length,
                latency_ms=round((perf_counter() - start) * 1000, 2),
                error_code=str(exc),
            )
        except (OSError, ValueError, TypeError, RuntimeError) as exc:
            return BiLSTMPrediction(
                status="unavailable",
                sequence_length=self.contract.max_length,
                latency_ms=round((perf_counter() - start) * 1000, 2),
                error_code=f"bilstm_{type(exc).__name__}",
            )
        native_label: BinaryPolarity = (
            "positive" if score >= self.contract.positive_threshold else "negative"
        )
        return BiLSTMPrediction(
            status="succeeded",
            native_label=native_label,
            model_score=score,
            model_artifact_hash=model_hash,
            tokenizer_artifact_hash=tokenizer_hash,
            sequence_length=self.contract.max_length,
            latency_ms=round((perf_counter() - start) * 1000, 2),
        )


def absa_input_from_execution(execution_or_result: Any) -> ABSAInput:
    """Adapt `absa_component.Execution` or `absa.ABSAResult` into `ABSAInput` without imports."""
    if isinstance(execution_or_result, ABSAInput):
        return execution_or_result
    if hasattr(execution_or_result, "attempts") and hasattr(execution_or_result, "result"):
        status = getattr(execution_or_result, "status", "failed")
        fallback_reason = getattr(execution_or_result, "fallback_reason", None)
        result = getattr(execution_or_result, "result", None)
        if result is None or status == "failed":
            return ABSAInput(
                status="failed",
                pipeline_version=getattr(execution_or_result, "pipeline_version", None),
                fallback_reason=fallback_reason,
                error_code=fallback_reason or "absa_failed",
            )
        return _absa_input_from_result(
            result,
            status_override=status,
            fallback_reason=fallback_reason,
        )
    if hasattr(execution_or_result, "aspects"):
        return _absa_input_from_result(execution_or_result)
    return ABSAInput(status="unavailable", error_code="invalid_absa_payload")


def _absa_input_from_result(
    result: Any,
    *,
    status_override: str | None = None,
    fallback_reason: str | None = None,
) -> ABSAInput:
    raw_status = status_override or getattr(result, "status", "succeeded")
    if raw_status == "succeeded":
        status: ComponentStatus = "succeeded"
    elif raw_status == "partial":
        status = "partial"
    elif raw_status == "unavailable":
        status = "unavailable"
    else:
        status = "failed"
    if status == "failed":
        return ABSAInput(
            status="failed",
            model_id=getattr(result, "model_id", None),
            pipeline_version=getattr(result, "pipeline_version", None),
            fallback_reason=fallback_reason,
            error_code=fallback_reason or "absa_failed",
        )
    aspects: list[ABSAAspectInput] = []
    for item in getattr(result, "aspects", ()) or ():
        ev_items = tuple(
            ABSAEvidenceInput(
                polarity=getattr(ev, "polarity", "unknown"),
                text=getattr(ev, "text", ""),
                start_char=getattr(ev, "start_char", None),
                end_char=getattr(ev, "end_char", None),
            )
            for ev in (getattr(item, "evidence", ()) or ())
        )
        aspects.append(
            ABSAAspectInput(
                aspect=str(getattr(item, "aspect", "")),
                sentiment=getattr(item, "sentiment", "unknown"),
                evidence=ev_items,
            )
        )
    return ABSAInput(
        status=status,
        aspects=tuple(aspects),
        model_id=getattr(result, "model_id", None),
        pipeline_version=getattr(result, "pipeline_version", None),
        fallback_reason=fallback_reason,
    )


def summarize_absa_evidence(absa: ABSAInput | None) -> ABSAEvidenceBalance:
    """Compute aspect polarity counts and polar evidence-span balance from ABSA output."""
    if absa is None:
        return ABSAEvidenceBalance(status="unavailable", error_code="absa_unavailable")
    if absa.status in {"unavailable", "failed"}:
        return ABSAEvidenceBalance(
            status=absa.status,
            model_id=absa.model_id,
            pipeline_version=absa.pipeline_version,
            fallback_reason=absa.fallback_reason,
            error_code=absa.error_code or "absa_failed",
        )

    aspect_counts = {
        "positive": 0,
        "negative": 0,
        "mixed": 0,
        "neutral": 0,
        "unknown": 0,
    }
    pos_evidence = 0
    neg_evidence = 0

    for item in absa.aspects:
        aspect_counts[item.sentiment] += 1
        if item.evidence:
            pos_evidence += sum(1 for ev in item.evidence if ev.polarity == "positive")
            neg_evidence += sum(1 for ev in item.evidence if ev.polarity == "negative")
        elif item.sentiment == "positive":
            pos_evidence += 1
        elif item.sentiment == "negative":
            neg_evidence += 1
        elif item.sentiment == "mixed":
            pos_evidence += 1
            neg_evidence += 1

    total_polar = pos_evidence + neg_evidence
    minority_share = (
        round(min(pos_evidence, neg_evidence) / total_polar, 6) if total_polar else None
    )

    return ABSAEvidenceBalance(
        status=absa.status,
        total_aspects=len(absa.aspects),
        positive_aspects=aspect_counts["positive"],
        negative_aspects=aspect_counts["negative"],
        mixed_aspects=aspect_counts["mixed"],
        neutral_aspects=aspect_counts["neutral"],
        unknown_aspects=aspect_counts["unknown"],
        positive_evidence_count=pos_evidence,
        negative_evidence_count=neg_evidence,
        total_polar_evidence=total_polar,
        minority_evidence_share=minority_share,
        model_id=absa.model_id,
        pipeline_version=absa.pipeline_version,
        fallback_reason=absa.fallback_reason,
        error_code=absa.error_code,
    )


def resolve_overall_sentiment(
    bilstm: BiLSTMPrediction,
    absa: ABSAInput | None = None,
    *,
    minority_share_threshold: float = MIXED_MINORITY_SHARE_THRESHOLD,
) -> OverallSentimentResult:
    """Resolve `positive`/`negative`/`mixed` deterministically from BiLSTM + ABSA evidence."""
    balance = summarize_absa_evidence(absa)

    if bilstm.status != "succeeded" or bilstm.native_label is None or bilstm.model_score is None:
        return OverallSentimentResult(
            status="unavailable",
            decision_rule="bilstm_unavailable",
            bilstm=bilstm,
            absa=balance,
        )

    base_label: BinaryPolarity = bilstm.native_label
    if balance.status in {"unavailable", "failed"}:
        return OverallSentimentResult(
            status="succeeded",
            resolved_label=base_label,
            native_label=base_label,
            model_score=bilstm.model_score,
            decision_rule="bilstm_fallback_absa_unavailable",
            bilstm=bilstm,
            absa=balance,
        )

    if balance.total_aspects == 0:
        return OverallSentimentResult(
            status="succeeded",
            resolved_label=base_label,
            native_label=base_label,
            model_score=bilstm.model_score,
            decision_rule="bilstm_only_no_aspects",
            bilstm=bilstm,
            absa=balance,
        )

    if balance.total_polar_evidence == 0:
        return OverallSentimentResult(
            status="succeeded",
            resolved_label=base_label,
            native_label=base_label,
            model_score=bilstm.model_score,
            decision_rule="bilstm_only_non_polar_aspects",
            bilstm=bilstm,
            absa=balance,
        )

    minority_count = min(balance.positive_evidence_count, balance.negative_evidence_count)
    if minority_count == 0:
        return OverallSentimentResult(
            status="succeeded",
            resolved_label=base_label,
            native_label=base_label,
            model_score=bilstm.model_score,
            decision_rule="bilstm_base_unipolar_absa",
            bilstm=bilstm,
            absa=balance,
        )

    share = balance.minority_evidence_share or 0.0
    if share >= minority_share_threshold:
        return OverallSentimentResult(
            status="succeeded",
            resolved_label="mixed",
            native_label=base_label,
            model_score=bilstm.model_score,
            decision_rule="absa_substantial_opposing_evidence",
            bilstm=bilstm,
            absa=balance,
        )

    return OverallSentimentResult(
        status="succeeded",
        resolved_label=base_label,
        native_label=base_label,
        model_score=bilstm.model_score,
        decision_rule="bilstm_dominant_with_minor_opposing_evidence",
        bilstm=bilstm,
        absa=balance,
    )


class OverallSentimentService:
    """FastAPI-injectable service coordinating lazy BiLSTM inference and deterministic mixing."""

    def __init__(
        self,
        predictor: Callable[[str], BiLSTMPrediction],
        *,
        absa_analyzer: Callable[[str], Any] | None = None,
        minority_share_threshold: float = MIXED_MINORITY_SHARE_THRESHOLD,
    ) -> None:
        self.predictor = predictor
        self.absa_analyzer = absa_analyzer
        self.minority_share_threshold = minority_share_threshold

    @classmethod
    def from_settings(
        cls,
        settings: SentimentSettingsProtocol,
        *,
        absa_analyzer: Callable[[str], Any] | None = None,
    ) -> OverallSentimentService:
        return cls(
            predictor=BiLSTMPredictor.from_settings(settings),
            absa_analyzer=absa_analyzer,
            minority_share_threshold=settings.bilstm_mixed_minority_share,
        )

    def analyze(self, text: str, *, absa_input: Any = None) -> OverallSentimentResult:
        bilstm = self.predictor(text)
        if absa_input is not None:
            resolved_absa = absa_input_from_execution(absa_input)
        elif self.absa_analyzer is not None:
            try:
                resolved_absa = absa_input_from_execution(self.absa_analyzer(text))
            except Exception as exc:
                resolved_absa = ABSAInput(
                    status="failed",
                    error_code=f"absa_{type(exc).__name__}",
                )
        else:
            resolved_absa = ABSAInput(status="unavailable", error_code="absa_not_configured")
        return resolve_overall_sentiment(
            bilstm,
            resolved_absa,
            minority_share_threshold=self.minority_share_threshold,
        )
