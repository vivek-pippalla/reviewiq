"""Prepare bounded, version-matched excerpts from authorized retrieval hits."""

import re
from typing import Any

from sqlalchemy import text

from app.routes import DB


def prepare(db: DB, hits: list[dict[str, Any]], aspect: str | None) -> list[dict[str, Any]]:
    evidence: list[dict[str, Any]] = []
    for hit in hits:
        rows = (
            db.execute(
                text("""SELECT p.resolved_label, a.aspect_key, a.sentiment, e.evidence_text,
                    e.polarity FROM reviews r
                LEFT JOIN review_predictions p ON p.review_id=r.id
                  AND p.pipeline_version=:pipeline AND p.result_version=:version
                LEFT JOIN review_aspects a ON a.review_id=p.review_id
                  AND a.pipeline_version=p.pipeline_version AND a.result_version=p.result_version
                LEFT JOIN review_aspect_evidence e ON e.review_aspect_id=a.id
                WHERE r.id=:id AND r.product_id=:product AND r.raw_text=:original
                ORDER BY a.aspect_key,e.ordinal"""),
                dict(
                    id=hit["source_id"],
                    product=hit["product_id"],
                    pipeline=hit["pipeline_version"],
                    version=hit["result_version"],
                    original=hit["excerpt"],
                ),
            )
            .mappings()
            .all()
        )
        if not rows:
            continue
        original = hit["excerpt"].strip()
        aspects = {row["aspect_key"] for row in rows}
        candidates = []
        if aspect is None:
            candidates.append((rows[0]["resolved_label"], original))
        else:
            for row in rows:
                if row["aspect_key"] != aspect:
                    continue
                quote = row["evidence_text"]
                if quote is None and aspects == {aspect} and not re.search(r"[.!?]\s+\S", original):
                    quote = original
                if quote and quote.strip() and quote in original:
                    label = row["sentiment"]
                    if row["polarity"] and row["polarity"] != label and label != "mixed":
                        label = None
                    candidates.append((label, quote.strip()))
        for label, quote in dict.fromkeys(candidates):
            if len(quote) <= 600 and len(evidence) < 20:
                evidence.append(dict(label=label or "unresolved", quote=quote, hit=hit))
    return evidence
