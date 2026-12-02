"""JSON-lines bridge for running the pinned embedder in a model-capable local Python."""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.embeddings import embed  # noqa: E402, I001


for line in sys.stdin:
    try:
        vectors = embed(json.loads(line))
        print(json.dumps(vectors), flush=True)
    except Exception as error:
        print(json.dumps({"error": type(error).__name__}), flush=True)
