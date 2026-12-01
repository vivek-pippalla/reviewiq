"""Explicit local resource initialization; never patches tokenizer APIs or ABSA algorithms."""

from __future__ import annotations

import os

from summary_component import INFERENCE_LOCK, snapshot

DEBERTA_REVISION = "10c9dff335a44073e1352360c3a7bc54dc58eb01"
_loaded_revision = None


def prepare_absa():
    """Initialize the canonical classifier singleton using resolved local artifacts.

    Transformers 4.57.3's model-ID tokenizer path probes Hub model metadata even
    in offline mode. Local-directory loading bypasses that probe without changing
    tokenizer options, weights, preprocessing or canonical classifier execution.
    """
    import absa

    global _loaded_revision
    with absa._model_lock:
        if absa._classifier is not None:
            return _loaded_revision  # Unknown if initialized outside this boundary.
        revision = os.getenv("REVIEWIQ_DEBERTA_REVISION", DEBERTA_REVISION)
        path = snapshot(absa.MODEL_ID, revision, os.getenv("REVIEWIQ_DEBERTA_PATH", ""))
        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer

        tokenizer = AutoTokenizer.from_pretrained(str(path), local_files_only=True)
        model = AutoModelForSequenceClassification.from_pretrained(str(path), local_files_only=True)
        model.eval()
        model.to(torch.device("cpu"))
        absa._classifier = (tokenizer, model, torch)
        _loaded_revision = revision if not os.getenv("REVIEWIQ_DEBERTA_PATH") else None
        return _loaded_revision


class TraditionalABSA:
    def __init__(self):
        self.revision = None

    def __call__(self, text):
        import absa

        with INFERENCE_LOCK:
            self.revision = prepare_absa()
            return absa.analyze_absa(text)
