"""P4C orchestration on the Phase 3 ledger; model imports occur only in the worker."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import asdict
from threading import Event, Thread
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import Engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.ingestion_csv import CsvProblem
from app.ingestion_repo import audit_job, one
from app.ingestion_work import fail_attempt
from app.sentiment import ABSAInput, BiLSTMPrediction, resolve_overall_sentiment
from app.settings import Settings

COMPONENTS = ("absa", "bilstm", "summary")
GOOD = {"succeeded", "passthrough"}
Payload = dict[str, Any]


def request_enrichment(
    db: Session,
    review_id: UUID,
    pipeline: str,
    actor: UUID,
    request_id: str,
    force: bool = False,
    parent: UUID | None = None,
) -> Any:
    # Serialize version allocation without updating the immutable source row.
    if one(db, "SELECT id FROM reviews WHERE id=:id FOR UPDATE", id=review_id) is None:
        raise CsvProblem("review_not_found", 404)
    active = one(
        db,
        """SELECT * FROM ingestion_jobs WHERE review_id=:r AND pipeline_version=:p
        AND state IN ('queued','running','retry_wait')""",
        r=review_id,
        p=pipeline,
    )
    if active is not None:
        raise CsvProblem("enrichment_active", 409)
    prior = one(
        db,
        """SELECT * FROM ingestion_jobs WHERE review_id=:r AND pipeline_version=:p
        ORDER BY result_version DESC LIMIT 1""",
        r=review_id,
        p=pipeline,
    )
    if prior is not None and prior["state"] == "succeeded" and not force:
        return prior
    checkpoints: Payload = {}
    if parent is not None:
        old = one(db, "SELECT component_state FROM ingestion_jobs WHERE id=:id", id=parent)
        if old:
            checkpoints = {k: v for k, v in old["component_state"].items() if v["status"] in GOOD}
    job = one(
        db,
        """INSERT INTO ingestion_jobs
        (id,kind,source_system,requested_by,request_id,review_id,pipeline_version,result_version,
         parent_job_id,component_state)
        VALUES (:id,'enrichment','internal',:actor,:request,:review,:pipeline,:version,:parent,
          CAST(:state AS jsonb)) RETURNING *""",
        id=uuid4(),
        actor=actor,
        request=request_id,
        review=review_id,
        pipeline=pipeline,
        version=prior["result_version"] + 1 if prior else 1,
        parent=parent,
        state=json.dumps(checkpoints),
    )
    assert job is not None
    audit_job(db, job, "enrichment.queued")
    return job


def claim_enrichment(engine: Engine, identity: UUID, token: UUID) -> bool:
    with Session(engine) as db, db.begin():
        job = one(
            db,
            """UPDATE ingestion_jobs SET state='running',attempt=attempt+1,
            attempt_in_cycle=attempt_in_cycle+1,lease_token=:token,
            lease_until=clock_timestamp()+interval '60 seconds',
            started_at=COALESCE(started_at,now()),ended_at=NULL,last_error_code=NULL
            WHERE id=:id AND kind='enrichment' AND state='queued' AND attempt_in_cycle<3
            RETURNING *""",
            id=identity,
            token=token,
        )
        if job is None:
            return False
        audit_job(db, job, "enrichment.started")
        return True


@contextmanager
def renew_lease(engine: Engine, identity: UUID, token: UUID) -> Iterator[None]:
    stop = Event()

    def renew() -> None:
        while not stop.wait(15):
            try:
                with Session(engine) as db, db.begin():
                    row = one(
                        db,
                        """UPDATE ingestion_jobs
                        SET lease_until=clock_timestamp()+interval '60 seconds'
                        WHERE id=:id AND state='running' AND lease_token=:token
                          AND lease_until>clock_timestamp() RETURNING id""",
                        id=identity,
                        token=token,
                    )
                    if row is None:
                        return
            except Exception:
                # Losing the lease prevents later persistence; reconciliation owns recovery.
                return

    thread = Thread(target=renew, daemon=True)
    thread.start()
    try:
        yield
    finally:
        stop.set()
        thread.join(timeout=6)


def tracked_call(
    engine: Engine,
    job: Any,
    task: str,
    provider: str,
    model: str,
    config: Payload,
    call: Callable[..., Any],
    run_ids: list[str],
    prompt_version: str | None = None,
    prompt_hash: str | None = None,
) -> Callable[..., Any]:
    """Persist a started run before each real provider invocation, including fallback calls."""

    def invoke(source: str) -> Any:
        identity = uuid4()
        with Session(engine) as db, db.begin():
            prior = one(
                db,
                """SELECT id FROM model_runs WHERE job_id=:job AND task=:task
                AND provider=:provider ORDER BY started_at DESC LIMIT 1""",
                job=job["id"],
                task=task,
                provider=provider,
            )
            db.execute(
                text("""INSERT INTO model_runs
                (id,run_granularity,task,request_id,job_id,provider,model_name,pipeline_version,
                 prompt_version,prompt_hash,status,metadata_json,retry_of_model_run_id)
                VALUES (:id,:granularity,:task,:request,:job,:provider,:model,:pipeline,
                 :prompt_version,:prompt_hash,'started',CAST(:metadata AS jsonb),:retry)"""),
                dict(
                    id=identity,
                    granularity="llm_call" if provider == "ollama" else "batch",
                    task=task,
                    request=job["request_id"],
                    job=job["id"],
                    provider=provider,
                    model=model,
                    pipeline=job["pipeline_version"],
                    prompt_version=prompt_version,
                    prompt_hash=prompt_hash,
                    metadata=json.dumps(config),
                    retry=prior["id"] if prior else None,
                ),
            )
        run_ids.append(str(identity))
        # The component supplies validated attempt results below. If killed, this run remains
        # started until lease recovery records interruption, rather than inventing success.
        try:
            return call(source)
        finally:
            for name in ("revision", "last_usage", "last_prompt_hash", "last_config"):
                if hasattr(call, name):
                    setattr(invoke, name, getattr(call, name))

    return invoke


def finish_runs(engine: Engine, ids: list[str], attempts: list[Payload]) -> None:
    if len(ids) != len(attempts):
        raise ValueError("invalid_attempt_contract")
    with Session(engine) as db, db.begin():
        for identity, attempt in zip(ids, attempts, strict=True):
            db.execute(
                text("""UPDATE model_runs SET status=:status,model_version=:revision,
                input_tokens=:input,output_tokens=:output,latency_ms=:latency,error_code=:error,
                prompt_hash=COALESCE(:prompt_hash,prompt_hash),
                metadata_json=metadata_json || CAST(:metadata AS jsonb),
                ended_at=now() WHERE id=:id AND status='started'"""),
                dict(
                    id=UUID(identity),
                    status="succeeded"
                    if attempt["status"] in {"succeeded", "partial"}
                    else "failed",
                    revision=attempt.get("revision"),
                    input=attempt.get("input_tokens"),
                    output=attempt.get("output_tokens"),
                    latency=max(0, round(attempt.get("latency_ms") or 0)),
                    error=attempt.get("error"),
                    prompt_hash=attempt.get("prompt_hash"),
                    metadata=json.dumps({"generation": attempt.get("configuration")})
                    if attempt.get("configuration") is not None
                    else "{}",
                ),
            )


def execute_component(
    engine: Engine, job: Any, settings: Settings, task: str, source: str
) -> Payload:
    # These imports never run in the FastAPI process or during application startup.
    from app.sentiment import BiLSTMPredictor, absa_input_from_execution

    ids: list[str] = []
    if task == "bilstm":
        predictor = BiLSTMPredictor.from_settings(settings)
        config = predictor.contract.model_dump(mode="json")
        raw = tracked_call(
            engine, job, task, "tensorflow", "legacy-bilstm-v1", config, predictor.predict, ids
        )(source)
        attempts = [
            dict(
                status=raw.status,
                revision=raw.model_artifact_hash,
                latency_ms=raw.latency_ms,
                error=raw.error_code,
            )
        ]
        payload = raw.model_dump(mode="json")
        data: Payload = dict(
            status=raw.status, payload=payload, config=config, reason=raw.error_code
        )
    else:
        from summary_component import (  # type: ignore[import-not-found]
            FLAN_MODEL_ID,
            FLAN_PROMPT_VERSION,
            Summarizer,
            summary_prompt,
        )

        if task == "absa":
            from absa import MODEL_ID  # type: ignore[import-not-found]
            from absa_component import PROMPT, Analyzer  # type: ignore[import-not-found]

            analyzer = Analyzer()
            config = asdict(analyzer.config)
            analyzer.primary = tracked_call(
                engine,
                job,
                task,
                "ollama",
                analyzer.config.model,
                config,
                analyzer.primary,
                ids,
                "absa-evidence-2",
                hashlib.sha256(PROMPT.encode()).hexdigest(),
            )
            original_fallback = analyzer.fallback
            wrapped = tracked_call(
                engine, job, task, "transformers", MODEL_ID, config, original_fallback, ids
            )
            analyzer.fallback = wrapped
            result = analyzer.analyze(source, reprocess=True)
            # The wrapper must retain the actual fallback revision populated on its original callable.
            attempts = [asdict(a) for a in result.attempts]
            if attempts and attempts[-1]["provider"] == "transformers":
                attempts[-1]["revision"] = getattr(original_fallback, "revision", None)
            payload = asdict(result)
            payload["attempts"] = attempts
            data = dict(
                status=result.status,
                payload=payload,
                config=config,
                normalized=absa_input_from_execution(result).model_dump(mode="json"),
                reason=result.fallback_reason,
            )
        else:
            summarizer = Summarizer()
            config = asdict(summarizer.config)
            summarizer.primary = tracked_call(
                engine,
                job,
                task,
                "ollama",
                summarizer.config.model,
                config,
                summarizer.primary,
                ids,
                "review-summary-4",
                hashlib.sha256(summary_prompt(summarizer.config).encode()).hexdigest(),
            )
            fallback = summarizer.fallback
            fallback_config = dict(
                config,
                flan_model=FLAN_MODEL_ID,
                flan_revision=summarizer.config.revision,
            )
            summarizer.fallback = tracked_call(
                engine,
                job,
                task,
                "transformers",
                FLAN_MODEL_ID,
                fallback_config,
                fallback,
                ids,
                FLAN_PROMPT_VERSION,
            )
            result = summarizer.summarize(source, reprocess=True)
            attempts = [asdict(a) for a in result.attempts]
            data = dict(
                status=result.status,
                payload=asdict(result),
                config=config,
                reason=result.fallback_reason,
            )
    finish_runs(engine, ids, attempts)
    data["run_ids"] = ids
    data["successful_run"] = next(
        (
            identity
            for identity, a in reversed(list(zip(ids, attempts, strict=True)))
            if a["status"] in {"succeeded", "partial"}
        ),
        None,
    )
    # JSON converts dataclass tuples to their persistence representation.
    return json.loads(json.dumps(data))  # type: ignore[no-any-return]


def validate_component(task: str, data: Payload, source: str) -> None:
    if data["status"] not in {"succeeded", "partial", "unavailable", "failed", "passthrough"}:
        raise ValueError("invalid_component_status")
    if task == "absa":
        normalized = ABSAInput.model_validate(data["normalized"])
        for aspect in normalized.aspects:
            for span in aspect.evidence:
                if span.start_char is not None or span.end_char is not None:
                    if (
                        span.start_char is None
                        or span.end_char is None
                        or not 0 <= span.start_char < span.end_char <= len(source)
                        or source[span.start_char : span.end_char] != span.text
                    ):
                        raise ValueError("invalid_evidence_offsets")
        if any(
            a.sentiment == "unknown" or any(e.polarity == "unknown" for e in a.evidence)
            for a in normalized.aspects
        ):
            data["status"] = "partial"
    elif task == "bilstm":
        value = BiLSTMPrediction.model_validate(data["payload"])
        if value.status == "succeeded" and (
            value.native_label is None or value.model_score is None
        ):
            raise ValueError("invalid_binary_prediction")
    elif data["status"] in {"passthrough", "unavailable"}:
        if data["payload"]["text"] != source:
            raise ValueError("invalid_summary_passthrough")
    elif data["status"] == "succeeded":
        output = data["payload"].get("text", "")
        if not output.strip() or len(output) > 20_000:
            raise ValueError("invalid_summary_output")
        if output == source:
            # A completed provider call is distinct from producing a changed summary.
            data["status"] = "passthrough"
            data["reason"] = "unchanged_output"


def finalize(db: Session, job: Any, source: str, state: Payload, settings: Settings) -> None:
    absa, bilstm, summary = (state[k] for k in COMPONENTS)
    overall = resolve_overall_sentiment(
        BiLSTMPrediction.model_validate(bilstm["payload"]),
        ABSAInput.model_validate(absa["normalized"]),
        minority_share_threshold=settings.bilstm_mixed_minority_share,
    )
    common = dict(
        review=job["review_id"],
        pipeline=job["pipeline_version"],
        version=job["result_version"],
        job=job["id"],
    )
    db.execute(
        text("""INSERT INTO review_predictions(id,review_id,job_id,pipeline_version,result_version,
        bilstm_model_run_id,absa_model_run_id,status,native_label,model_score,resolved_label,provenance)
        VALUES (:id,:review,:job,:pipeline,:version,:bilstm,:absa,:status,:native,:score,:resolved,
          CAST(:provenance AS jsonb))"""),
        dict(
            common,
            id=uuid4(),
            bilstm=bilstm["successful_run"],
            absa=absa["successful_run"],
            status=overall.status,
            native=overall.native_label,
            score=overall.model_score,
            resolved=overall.resolved_label,
            provenance=overall.model_dump_json(),
        ),
    )
    raw_result = absa["payload"].get("result")
    for aspect in (raw_result or {}).get("aspects", []):
        if aspect["sentiment"] == "unknown":
            continue  # Unknown remains in the job's raw component checkpoint, never a confirmed row.
        identity = uuid4()
        db.execute(
            text("""INSERT INTO review_aspects(id,review_id,model_run_id,pipeline_version,
            result_version,aspect_key,sentiment) VALUES (:id,:review,:run,:pipeline,:version,:key,:sentiment)"""),
            dict(
                common,
                id=identity,
                run=absa["successful_run"],
                key=aspect["aspect"],
                sentiment=aspect["sentiment"],
            ),
        )
        for ordinal, span in enumerate(aspect["evidence"]):
            if span["polarity"] == "unknown":
                continue
            db.execute(
                text("""INSERT INTO review_aspect_evidence(id,review_aspect_id,ordinal,
                raw_mention,evidence_text,span_start,span_end,polarity,model_run_id)
                VALUES (:id,:aspect,:ordinal,:mention,:evidence,:start,:end,:polarity,:run)"""),
                dict(
                    id=uuid4(),
                    aspect=identity,
                    ordinal=ordinal,
                    # The component associates mentions at aspect level. Prefer a verbatim
                    # mention present in this span; retain the full list in the checkpoint.
                    mention=next(
                        (m for m in aspect["mentions"] if m in span["text"]), aspect["mentions"][0]
                    ),
                    evidence=span["text"],
                    start=span["start_char"],
                    end=span["end_char"],
                    polarity=span["polarity"],
                    run=absa["successful_run"],
                ),
            )
    db.execute(
        text("""INSERT INTO review_summaries(id,review_id,job_id,pipeline_version,result_version,
        summary_text,model_run_id,status,fallback_reason,provenance)
        VALUES (:id,:review,:job,:pipeline,:version,:summary,:run,:status,:reason,CAST(:provenance AS jsonb))"""),
        dict(
            common,
            id=uuid4(),
            summary=summary["payload"].get("text") or source,
            run=summary["successful_run"] if summary["status"] == "succeeded" else None,
            status=summary["status"],
            reason=summary.get("reason"),
            provenance=json.dumps(summary),
        ),
    )


def process_enrichment(
    engine: Engine,
    settings: Settings,
    identity: UUID,
    token: UUID,
    execute: Callable[..., Payload] = execute_component,
) -> None:
    with Session(engine) as db:
        job = one(
            db,
            """SELECT j.*,r.raw_text FROM ingestion_jobs j JOIN reviews r ON r.id=j.review_id
            WHERE j.id=:id AND state='running' AND lease_token=:token AND lease_until>clock_timestamp()""",
            id=identity,
            token=token,
        )
        if job is None:
            return
        state = dict(job["component_state"])
    source = job["raw_text"]
    with renew_lease(engine, identity, token):
        for task in COMPONENTS:
            if task in state and state[task]["status"] in GOOD:
                continue
            try:
                data = execute(engine, job, settings, task, source)
                validate_component(task, data, source)
            except SQLAlchemyError:
                raise
            except Exception:
                # Component construction/contract errors must not prevent the independent tasks.
                with Session(engine) as db, db.begin():
                    db.execute(
                        text("""UPDATE model_runs SET status='failed',ended_at=now(),
                        error_code='component_execution_error' WHERE job_id=:id AND task=:task
                        AND status='started'"""),
                        dict(id=identity, task=task),
                    )
                data = dict(
                    status="unavailable",
                    reason="component_execution_error",
                    run_ids=[],
                    successful_run=None,
                    payload={},
                )
                if task == "bilstm":
                    data["payload"] = BiLSTMPrediction(
                        status="unavailable", error_code="component_execution_error"
                    ).model_dump(mode="json")
                elif task == "absa":
                    data["normalized"] = ABSAInput(
                        status="unavailable", error_code="component_execution_error"
                    ).model_dump(mode="json")
                else:
                    data["payload"] = {"text": source}
            with Session(engine) as db, db.begin():
                saved = one(
                    db,
                    """UPDATE ingestion_jobs SET component_state=
                    component_state || jsonb_build_object(CAST(:task AS text),CAST(:data AS jsonb))
                    WHERE id=:id AND state='running' AND lease_token=:token
                    AND lease_until>clock_timestamp() RETURNING id""",
                    id=identity,
                    token=token,
                    task=task,
                    data=json.dumps(data),
                )
                if saved is None:
                    return
            state[task] = data
        with Session(engine) as db, db.begin():
            locked = one(
                db,
                """SELECT * FROM ingestion_jobs WHERE id=:id AND state='running'
                AND lease_token=:token AND lease_until>clock_timestamp() FOR UPDATE""",
                id=identity,
                token=token,
            )
            if locked is None:
                return
            complete = all(v["status"] in GOOD for v in state.values())
            permanent = any(v.get("reason") == "invalid_input" for v in state.values())
            if not complete and locked["attempt_in_cycle"] < 3 and not permanent:
                fail_attempt(db, identity, token, "nlp_component_unavailable")
                return
            finalize(db, locked, source, state, settings)
            terminal = (
                "succeeded"
                if complete
                else ("partial" if any(v["status"] in GOOD for v in state.values()) else "failed")
            )
            finished = one(
                db,
                """UPDATE ingestion_jobs SET state=:state,lease_token=NULL,
                lease_until=NULL,ended_at=now(),last_error_code=:error WHERE id=:id RETURNING *""",
                id=identity,
                state=terminal,
                error=None if complete else "nlp_component_unavailable",
            )
            assert finished is not None
            audit_job(db, finished, "enrichment." + terminal)


def run_enrichment(job_id: str) -> None:
    from app.db import make_engine

    config = Settings()
    if not config.nlp_enabled:
        raise RuntimeError("nlp_worker_required")
    engine = make_engine(config)
    identity, token = UUID(job_id), uuid4()
    try:
        if claim_enrichment(engine, identity, token):
            try:
                process_enrichment(engine, config, identity, token)
            except Exception:
                with Session(engine) as db, db.begin():
                    fail_attempt(db, identity, token, "nlp_execution_error")
    finally:
        engine.dispose()
