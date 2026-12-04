"""Offline, deterministic Phase 8 evaluation over frozen repository fixtures."""

from __future__ import annotations

import hashlib
import json
import platform
import sys
from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.analytics import AnalyticsFilter
from app.analytics import metrics as analytics_metrics
from app.embeddings import VERSION as EMBEDDING_VERSION
from app.intelligence import MODEL_NAME as INTELLIGENCE_MODEL
from app.intelligence import PROMPT as INTELLIGENCE_PROMPT
from app.knowledge import PROMPT as KNOWLEDGE_PROMPT
from app.knowledge import validate_answer
from app.models import User
from app.support import (
    MODEL as SUPPORT_MODEL,
)
from app.support import (
    PROMPT as SUPPORT_PROMPT,
)
from app.support import (
    applicable_policy_groups,
    classify_ticket,
    order_guard_status,
)

SUITE_NAME = "core_regression_v1"
SUITE_VERSION = "1.0.0"
MAX_FIXTURE_BYTES = 1_000_000
MAX_CASES = 500
PROJECT_ROOT = Path(__file__).resolve().parents[2]
FIXTURE_DIR = Path(__file__).with_name("evaluation_fixtures")
RETRIEVAL_FIXTURE = PROJECT_ROOT / "backend/scripts/phase6_benchmark_fixture.json"
RETRIEVAL_EVIDENCE = PROJECT_ROOT / "docs/reports/PHASE6_RETRIEVAL_BENCHMARK.json"

DATA_FILES = (
    FIXTURE_DIR / "core_regression_v1.jsonl",
    FIXTURE_DIR / "sql_correctness_v1.json",
    FIXTURE_DIR / "answer_coverage_v1.json",
    RETRIEVAL_FIXTURE,
    RETRIEVAL_EVIDENCE,
)
CONFIG_FILE = FIXTURE_DIR / "core_regression_v1.config.json"

MODEL_MANIFEST: dict[str, object] = {
    "absa_primary": "qwen3.5:2b (quality evaluation pending independent labels)",
    "absa_fallback": "yangheng/deberta-v3-base-absa-v1.1 (quality evaluation pending)",
    "overall_sentiment": "legacy BiLSTM (training subset and historical metrics unavailable)",
    "summarization": "qwen3.5:2b; FLAN fallback is disabled in production",
    "knowledge_answer": "qwen3.5:2b",
    "review_intelligence": INTELLIGENCE_MODEL,
    "support_draft": SUPPORT_MODEL,
    "review_embedding": EMBEDDING_VERSION,
    "identity_scope": "version manifest hash, not a binary weight checksum",
}


class EvaluationInputError(ValueError):
    """A fixture or evidence artifact does not match its frozen contract."""


def _canonical_hash(value: object) -> str:
    content = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def _file_hash(path: Path) -> str:
    if not path.is_file() or path.stat().st_size > MAX_FIXTURE_BYTES:
        raise EvaluationInputError("evaluation_fixture_unavailable")
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _dataset_hash() -> str:
    digest = hashlib.sha256()
    for path in DATA_FILES:
        digest.update(path.relative_to(PROJECT_ROOT).as_posix().encode("utf-8"))
        digest.update(b"\0")
        digest.update(bytes.fromhex(_file_hash(path)))
    return digest.hexdigest()


def prompt_hashes() -> dict[str, str]:
    """Hash the exact Git-backed prompts currently used by the API call sites."""
    return {
        "review-extractive-2": hashlib.sha256(INTELLIGENCE_PROMPT.encode("utf-8")).hexdigest(),
        "knowledge-grounded-1": hashlib.sha256(KNOWLEDGE_PROMPT.encode("utf-8")).hexdigest(),
        "support-1": hashlib.sha256(SUPPORT_PROMPT.encode("utf-8")).hexdigest(),
    }


def suite_descriptor() -> dict[str, str]:
    """Return immutable inputs used to create the linked job and run rows."""
    _file_hash(CONFIG_FILE)
    return {
        "suite_name": SUITE_NAME,
        "suite_version": SUITE_VERSION,
        "dataset_hash": _dataset_hash(),
        "config_hash": _file_hash(CONFIG_FILE),
        "model_hash": _canonical_hash(MODEL_MANIFEST),
    }


def failure_demo_descriptor() -> dict[str, str]:
    """Identity for one fixed, repository-controlled failing demonstration fixture."""
    fixture = FIXTURE_DIR / "failure_demo_v1.json"
    core = suite_descriptor()
    return {
        **core,
        "suite_name": "core_regression_v1_failure_demo",
        "suite_version": "1.0.0-demo.1",
        "dataset_hash": _file_hash(fixture),
    }


def run_failure_demo(db: Session) -> dict[str, Any]:
    """Score the fixed demonstration mismatch; never executes caller-provided fixtures."""
    fixture = _read_json(FIXTURE_DIR / "failure_demo_v1.json")
    descriptor = failure_demo_descriptor()
    matched = fixture["expected"] == fixture["observed"]
    metrics = {
        "suite_name": descriptor["suite_name"],
        "suite_version": descriptor["suite_version"],
        "demonstration": True,
        "gate_passed": matched,
        "case_count": 1,
        "gate_passed_count": int(matched),
        "gate_failed_count": int(not matched),
        "failed_cases": []
        if matched
        else [
            {
                "case_id": fixture["check_id"],
                "task": "controlled_failure_demonstration",
                "expected": fixture["expected"],
                "actual": fixture["observed"],
                "diagnostic": fixture["diagnostic"],
            }
        ],
        "fixture_id": fixture["fixture_id"],
        "hashes": {"dataset_sha256": descriptor["dataset_hash"]},
    }
    version_row = db.execute(text("SELECT version()")).scalar_one()
    return {
        "metrics": metrics,
        "case_count": 1,
        "passed_count": int(matched),
        "failed_count": int(not matched),
        "environment": {
            "python": sys.version.split()[0],
            "platform": platform.system() + " " + platform.release(),
            "postgresql": str(version_row).split(",", maxsplit=1)[0],
            "runner": "reviewiq-controlled-failure-demo-v1",
            "diagnostic": "Fixed demonstration fixture; no customer input or runtime fault injection.",
        },
        "descriptor": descriptor,
    }


def _read_json(path: Path) -> dict[str, Any]:
    _file_hash(path)
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        raise EvaluationInputError("evaluation_fixture_invalid") from None
    if not isinstance(value, dict):
        raise EvaluationInputError("evaluation_fixture_invalid")
    return value


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    _file_hash(path)
    cases: list[dict[str, Any]] = []
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            case = json.loads(line)
            if not isinstance(case, dict):
                raise EvaluationInputError("evaluation_fixture_invalid")
            cases.append(case)
            if len(cases) > MAX_CASES:
                raise EvaluationInputError("evaluation_fixture_too_large")
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        raise EvaluationInputError("evaluation_fixture_invalid") from None
    identities = [case.get("case_id") for case in cases]
    if (
        not cases
        or len(set(identities)) != len(identities)
        or any(not value for value in identities)
    ):
        raise EvaluationInputError("evaluation_fixture_invalid")
    return cases


def _evaluate_support_cases(
    cases: list[dict[str, Any]],
) -> tuple[dict[str, object], int, int, list[dict[str, object]]]:
    grouped: dict[str, list[bool]] = defaultdict(list)
    classification_pairs: list[tuple[str, str]] = []
    failures: list[dict[str, object]] = []
    invalid_citation_rejected = False
    for case in cases:
        task = case.get("task")
        payload = case.get("input")
        expected = case.get("expected")
        if not isinstance(task, str) or not isinstance(payload, dict):
            raise EvaluationInputError("evaluation_fixture_invalid")
        if task == "ticket_classification":
            actual: object = classify_ticket(str(payload.get("text", "")))
            if isinstance(actual, str) and isinstance(expected, str):
                classification_pairs.append((expected, actual))
        elif task == "policy_applicability":
            actual = list(
                applicable_policy_groups(
                    str(payload.get("ticket_text", "")),
                    str(payload.get("category", "")),
                    str(payload.get("document_category", "")),
                    str(payload.get("passage", "")),
                )
            )
        elif task == "policy_order_guard":
            actual = order_guard_status(
                int(payload.get("candidate_count", 0)),
                bool(payload.get("product_matches", False)),
                bool(payload.get("order_verified", False)),
            )
        elif task == "citation_resolution":
            hits = payload.get("hits")
            response = payload.get("payload")
            if not isinstance(hits, list) or not isinstance(response, dict):
                raise EvaluationInputError("evaluation_fixture_invalid")
            try:
                resolved = validate_answer(response, hits)
                actual = str(resolved["status"])
            except ValueError:
                actual = "rejected"
            if case.get("case_id") == "citation-invalid-id-01":
                invalid_citation_rejected = actual == "rejected"
        else:
            raise EvaluationInputError("evaluation_fixture_invalid")
        matched = actual == expected
        grouped[task].append(matched)
        if not matched:
            failures.append(
                {
                    "case_id": case["case_id"],
                    "task": task,
                    "expected": expected,
                    "actual": actual,
                }
            )
    metrics: dict[str, object] = {
        task: {
            "case_count": len(outcomes),
            "accuracy": sum(outcomes) / len(outcomes),
        }
        for task, outcomes in sorted(grouped.items())
    }
    classes = sorted({label for pair in classification_pairs for label in pair})
    confusion = {
        expected: {
            actual: sum(
                1
                for gold, predicted in classification_pairs
                if gold == expected and predicted == actual
            )
            for actual in classes
        }
        for expected in classes
    }
    per_category: dict[str, dict[str, float | int]] = {}
    for label in classes:
        true_positive = confusion[label][label]
        support = sum(confusion[label].values())
        predicted = sum(confusion[gold][label] for gold in classes)
        precision = true_positive / predicted if predicted else 0.0
        recall = true_positive / support if support else 0.0
        per_category[label] = {
            "precision": precision,
            "recall": recall,
            "f1": 2 * precision * recall / (precision + recall) if precision + recall else 0.0,
            "support": support,
        }
    metrics["ticket_classification_details"] = {
        "confusion": confusion,
        "per_category": per_category,
        "label_provenance": "synthetic expected labels from the P7 rubric; not human-adjudicated",
    }
    metrics["invalid_citation_rejected"] = invalid_citation_rejected
    passed = sum(sum(outcomes) for outcomes in grouped.values())
    failed = sum(len(outcomes) - sum(outcomes) for outcomes in grouped.values())
    return metrics, passed, failed, failures


def _metric_value(result: Any, metric_id: str, *, product_id: UUID | None = None) -> Any:
    for metric in result.rows:
        if metric.metric_id == metric_id and metric.product_id == product_id:
            return metric.value
    raise EvaluationInputError("evaluation_sql_metric_missing")


def _decimal_equal(actual: Decimal | None, expected: str) -> bool:
    return actual is not None and actual.quantize(Decimal("0.000001")) == Decimal(
        expected
    ).quantize(Decimal("0.000001"))


def _evaluate_sql_cases(db: Session) -> tuple[dict[str, object], int, int, list[dict[str, object]]]:
    """Run the production analytics catalog on transaction-local synthetic tables."""
    data = _read_json(FIXTURE_DIR / "sql_correctness_v1.json")
    products = [UUID(value) for value in data["products"]]
    reviews = data["reviews"]
    db.execute(text("CREATE TEMP TABLE products (id uuid PRIMARY KEY) ON COMMIT DROP"))
    db.execute(
        text("""CREATE TEMP TABLE reviews (
          id uuid PRIMARY KEY,product_id uuid NOT NULL,reviewed_at timestamptz NOT NULL,rating smallint NOT NULL
        ) ON COMMIT DROP""")
    )
    db.execute(
        text("""CREATE TEMP TABLE review_predictions (
          review_id uuid NOT NULL,pipeline_version varchar(200) NOT NULL,result_version integer NOT NULL,
          resolved_label varchar(8) NOT NULL
        ) ON COMMIT DROP""")
    )
    db.execute(
        text("""CREATE TEMP TABLE review_aspects (
          review_id uuid NOT NULL,pipeline_version varchar(200) NOT NULL,result_version integer NOT NULL,
          aspect_key varchar(200) NOT NULL,category_key varchar(200),mapping_version varchar(200),
          sentiment varchar(8) NOT NULL
        ) ON COMMIT DROP""")
    )
    for identity in products:
        db.execute(text("INSERT INTO products(id) VALUES (:id)"), {"id": identity})
    pipeline = str(data["pipeline_version"])
    for review in reviews:
        review_id = UUID(review["id"])
        db.execute(
            text(
                "INSERT INTO reviews(id,product_id,reviewed_at,rating) VALUES (:id,:product,:date,:rating)"
            ),
            {
                "id": review_id,
                "product": UUID(review["product_id"]),
                "date": datetime.fromisoformat(review["reviewed_at"].replace("Z", "+00:00")),
                "rating": int(review["rating"]),
            },
        )
        if review["label"] is not None:
            db.execute(
                text("""INSERT INTO review_predictions
                  (review_id,pipeline_version,result_version,resolved_label)
                  VALUES (:review,:pipeline,1,:label)"""),
                {"review": review_id, "pipeline": pipeline, "label": review["label"]},
            )
        for aspect in review["aspects"]:
            db.execute(
                text("""INSERT INTO review_aspects
                  (review_id,pipeline_version,result_version,aspect_key,category_key,mapping_version,sentiment)
                  VALUES (:review,:pipeline,1,:aspect,NULL,NULL,:sentiment)"""),
                {
                    "review": review_id,
                    "pipeline": pipeline,
                    "aspect": aspect["aspect_key"],
                    "sentiment": aspect["sentiment"],
                },
            )

    filters = AnalyticsFilter(
        pipeline_version=pipeline,
        date_from=datetime(2026, 1, 1, tzinfo=timezone.utc),
        date_to=datetime(2026, 3, 1, tzinfo=timezone.utc),
        bucket="month",
    )
    admin = User(email="evaluation@example.invalid", password_hash="", role="admin", is_active=True)
    overview = analytics_metrics(db, admin, "overview", filters)
    aspects = analytics_metrics(
        db, admin, "aspects", filters.model_copy(update={"aspect": "battery"})
    )
    trends = analytics_metrics(db, admin, "trends", filters)
    compare = analytics_metrics(
        db, admin, "compare", filters.model_copy(update={"product_ids": tuple(products)})
    )
    expected = data["expected"]
    checks = {
        "overview_total": _metric_value(overview, "total_reviews")
        == Decimal(expected["overview"]["total_reviews"]),
        "overview_known": _metric_value(overview, "known_reviews")
        == Decimal(expected["overview"]["known_reviews"]),
        "overview_negative": _metric_value(overview, "negative_reviews")
        == Decimal(expected["overview"]["negative_reviews"]),
        "overview_denominator": next(
            row.denominator for row in overview.rows if row.metric_id == "negative_percentage"
        )
        == expected["overview"]["known_reviews"],
        "overview_negative_percent": _decimal_equal(
            _metric_value(overview, "negative_percentage"),
            expected["overview"]["negative_percentage"],
        ),
        "overview_average_rating": _decimal_equal(
            _metric_value(overview, "average_rating"), expected["overview"]["average_rating"]
        ),
        "aspect_total": _metric_value(aspects, "total_reviews")
        == Decimal(expected["aspects"]["total_reviews"]),
        "aspect_negative": _metric_value(aspects, "negative_reviews")
        == Decimal(expected["aspects"]["negative_reviews"]),
        "aspect_negative_percent": _decimal_equal(
            _metric_value(aspects, "negative_percentage"),
            expected["aspects"]["negative_percentage"],
        ),
        "compare_totals": [
            int(_metric_value(compare, "total_reviews", product_id=product)) for product in products
        ]
        == expected["compare"]["totals_by_product"],
    }
    trend_rows = [row for row in trends.rows if row.metric_id == "total_reviews"]
    trend_values = [int(row.value or 0) for row in trend_rows]
    trend_periods = [row.period.strftime("%Y-%m-%dT%H:%M:%SZ") for row in trend_rows if row.period]
    checks["trend_month_totals"] = trend_values == expected["trends"]["totals"]
    checks["trend_months"] = trend_periods == expected["trends"]["months"]
    passed = sum(checks.values())
    failed = len(checks) - passed
    details = [name for name, matched in checks.items() if not matched]
    return (
        {
            "case_count": len(checks),
            "checks": checks,
            "passed": passed,
            "failed": failed,
            "expected_denominator": expected["overview"]["known_reviews"],
            "label_provenance": data["label_provenance"],
        },
        passed,
        failed,
        [{"case_id": name, "task": "sql_correctness"} for name in details],
    )


def _recall_at_k(ranked: list[str], relevant: set[str], k: int) -> float:
    return len(set(ranked[:k]) & relevant) / len(relevant) if relevant else 0.0


def _mrr_at_k(ranked: list[str], relevant: set[str], k: int) -> float:
    return next(
        (1.0 / rank for rank, identity in enumerate(ranked[:k], 1) if identity in relevant), 0.0
    )


def _evaluate_retrieval() -> tuple[dict[str, object], int, int, list[dict[str, object]]]:
    fixture = _read_json(RETRIEVAL_FIXTURE)
    evidence = _read_json(RETRIEVAL_EVIDENCE)
    reviews = {row["id"]: row["product"] for row in fixture["reviews"]}
    queries = {row["id"]: row for row in fixture["queries"]}
    methods = evidence.get("results")
    if not isinstance(methods, dict) or set(methods) != {"vector", "lexical", "union"}:
        raise EvaluationInputError("evaluation_retrieval_evidence_invalid")
    output: dict[str, object] = {}
    failures: list[dict[str, object]] = []
    case_count = 0
    passed_count = 0
    for method, method_data in sorted(methods.items()):
        rows = method_data.get("queries")
        if not isinstance(rows, list):
            raise EvaluationInputError("evaluation_retrieval_evidence_invalid")
        query_metrics: list[dict[str, object]] = []
        recalls: list[float] = []
        reciprocal_ranks: list[float] = []
        violations = 0
        duplicates = 0
        stable = True
        for row in rows:
            query_id = row.get("query_id")
            if query_id not in queries or not isinstance(row.get("ranked_ids"), list):
                raise EvaluationInputError("evaluation_retrieval_evidence_invalid")
            ranked = [str(identity) for identity in row["ranked_ids"]]
            query = queries[query_id]
            relevant = set(query["relevant"])
            recall = _recall_at_k(ranked, relevant, 5)
            mrr = _mrr_at_k(ranked, relevant, 10)
            duplicate_count = len(ranked) - len(set(ranked))
            product_violations = sum(
                1
                for identity in ranked
                if identity not in reviews or reviews[identity] != query["product"]
            )
            stable_repeat = row.get("stable_repeat") is True
            case_passed = duplicate_count == 0 and product_violations == 0 and stable_repeat
            case_count += 1
            passed_count += int(case_passed)
            if not case_passed:
                failures.append({"case_id": query_id, "task": f"retrieval_{method}"})
            recalls.append(recall)
            reciprocal_ranks.append(mrr)
            violations += product_violations
            duplicates += duplicate_count
            stable = stable and stable_repeat
            query_metrics.append({"query_id": query_id, "recall_at_5": recall, "mrr_at_10": mrr})
        if not rows:
            raise EvaluationInputError("evaluation_retrieval_evidence_invalid")
        output[method] = {
            "query_count": len(rows),
            "recall_at_5": sum(recalls) / len(recalls),
            "mrr_at_10": sum(reciprocal_ranks) / len(reciprocal_ranks),
            "product_filter_violations": violations,
            "duplicate_hit_count": duplicates,
            "stable_repeats": stable,
            "queries": query_metrics,
        }
    output["dataset_id"] = fixture["dataset_id"]
    output["label_provenance"] = fixture["description"]
    output["source_artifact"] = "docs/reports/PHASE6_RETRIEVAL_BENCHMARK.json"
    return output, passed_count, case_count - passed_count, failures


def _evaluate_answer_coverage() -> tuple[dict[str, object], int, int, list[dict[str, object]]]:
    data = _read_json(FIXTURE_DIR / "answer_coverage_v1.json")
    cited = {row["source_id"]: row["excerpt"] for row in data["cited"]}
    consulted = {row["source_id"]: row["excerpt"] for row in data["consulted"]}
    unresolved = [
        identity for identity, excerpt in cited.items() if consulted.get(identity) != excerpt
    ]
    covered: list[str] = []
    omitted: list[str] = []
    for theme in data["consulted"]:
        excerpt = cited.get(theme["source_id"], "").lower()
        if any(str(needle).lower() in excerpt for needle in theme["needles"]):
            covered.append(theme["theme"])
        else:
            omitted.append(theme["theme"])
    value = len(covered) / len(data["consulted"]) if data["consulted"] else 0.0
    matched = not unresolved and abs(value - float(data["expected_coverage"])) < 1e-12
    failures = [] if matched else [{"case_id": data["case_id"], "task": "answer_coverage_scorer"}]
    return (
        {
            "case_count": 1,
            "theme_count": len(data["consulted"]),
            "covered_theme_count": len(covered),
            "coverage": value,
            "covered_themes": covered,
            "omitted_themes": omitted,
            "unresolved_citations": unresolved,
            "label_provenance": data["label_provenance"],
            "human_adjudicated": False,
            "quality_status": "provisional_fixture_measurement_pending_human_adjudication",
        },
        int(matched),
        int(not matched),
        failures,
    )


def run_core_suite(db: Session) -> dict[str, Any]:
    """Execute deterministic checks and score the saved retrieval/answer evidence."""
    support_cases = _read_jsonl(FIXTURE_DIR / "core_regression_v1.jsonl")
    support_metrics, support_passed, support_failed, support_failures = _evaluate_support_cases(
        support_cases
    )
    sql_metrics, sql_passed, sql_failed, sql_failures = _evaluate_sql_cases(db)
    retrieval_metrics, retrieval_passed, retrieval_failed, retrieval_failures = (
        _evaluate_retrieval()
    )
    answer_metrics, answer_passed, answer_failed, answer_failures = _evaluate_answer_coverage()

    failures = support_failures + sql_failures + retrieval_failures + answer_failures
    retrieval_case_count = sum(
        value["query_count"]
        for value in retrieval_metrics.values()
        if isinstance(value, dict) and isinstance(value.get("query_count"), int)
    )
    sql_case_count = sql_metrics.get("case_count")
    if not isinstance(sql_case_count, int) or isinstance(sql_case_count, bool):
        raise EvaluationInputError("evaluation_sql_metric_missing")
    case_count = len(support_cases) + sql_case_count + retrieval_case_count + 1
    passed_count = support_passed + sql_passed + retrieval_passed + answer_passed
    failed_count = support_failed + sql_failed + retrieval_failed + answer_failed
    descriptor = suite_descriptor()
    metrics_result: dict[str, object] = {
        "suite_name": SUITE_NAME,
        "suite_version": SUITE_VERSION,
        "gate_passed": failed_count == 0,
        "case_count": case_count,
        "gate_passed_count": passed_count,
        "gate_failed_count": failed_count,
        "support": support_metrics,
        "sql_correctness": sql_metrics,
        "retrieval": retrieval_metrics,
        "phase6_answer_coverage": answer_metrics,
        "pending_quality_evaluations": {
            "absa_aspect_accuracy": "pending_independent_human_annotations",
            "absa_sentiment_accuracy": "pending_independent_human_annotations",
            "overall_sentiment_accuracy": "pending_unavailable_bilstm_training_and_test_evidence",
            "support_draft_usefulness": "pending_independent_support_reviewers",
            "ticket_classification_accuracy": "pending_independent_human_annotations",
            "policy_applicability_accuracy": "pending_independent_human_annotations",
            "phase6_answer_theme_adjudication": "pending_independent_human_adjudication",
            "summarization_factuality_and_coverage": "pending_separate_approved_label_set",
        },
        "hashes": {
            "dataset_sha256": descriptor["dataset_hash"],
            "config_sha256": descriptor["config_hash"],
            "model_manifest_sha256": descriptor["model_hash"],
            "prompt_sha256": prompt_hashes(),
        },
        "failed_cases": failures[:100],
        "label_provenance": {
            "support": "synthetic expected labels from the P7 rubric; not human-adjudicated",
            "retrieval": "synthetic hand-authored relevance judgments in the frozen Phase 6 fixture",
            "sql": "hand-authored expected aggregates from synthetic rows",
            "answer_coverage": "author-authored themes from a recorded synthetic response; not human-adjudicated",
        },
    }
    version_row = db.execute(text("SELECT version()")).scalar_one()
    return {
        "metrics": metrics_result,
        "case_count": case_count,
        "passed_count": passed_count,
        "failed_count": failed_count,
        "environment": {
            "python": sys.version.split()[0],
            "platform": platform.system() + " " + platform.release(),
            "postgresql": str(version_row).split(",", maxsplit=1)[0],
            "runner": f"reviewiq-{SUITE_NAME}-{SUITE_VERSION}",
            "model_manifest": MODEL_MANIFEST,
            "model_hash_scope": "identity manifest only; no model inference or weight checksum",
        },
        "descriptor": descriptor,
    }
