"""Document indexing through the existing leased RQ job ledger."""

import json
from dataclasses import asdict
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db import make_engine
from app.document_chunks import chunk_document
from app.document_extract import extract_document
from app.embeddings import MODEL_ID, REVISION, VERSION, embed, validate_embedding
from app.enrichment import renew_lease
from app.ingestion_csv import MAX_BYTES, CsvProblem
from app.ingestion_repo import one
from app.ingestion_storage import read_upload
from app.ingestion_work import claim, fail_attempt
from app.settings import Settings


def run_document(identity: str) -> None:
    settings = Settings()
    engine = make_engine(settings)
    job_id, token, run_id = UUID(identity), uuid4(), uuid4()
    try:
        if not claim(engine, job_id, token):
            return
        with renew_lease(engine, job_id, token):
            with Session(engine) as db, db.begin():
                document = one(db, "SELECT * FROM documents WHERE ingestion_job_id=:id", id=job_id)
                if document is None:
                    raise ValueError("document_missing")
                job = one(db, "SELECT * FROM ingestion_jobs WHERE id=:id", id=job_id)
                assert job is not None
                db.execute(
                    text("UPDATE documents SET status='extracting' WHERE id=:id"),
                    {"id": document["id"]},
                )
                db.execute(
                    text("""INSERT INTO model_runs
                  (id,run_granularity,task,request_id,job_id,provider,model_name,model_version,
                   pipeline_version,status) VALUES
                  (:id,'batch','document_embedding',:request,:job,'transformers',:model,:revision,
                   :version,'started')"""),
                    dict(
                        id=run_id,
                        request=job["request_id"],
                        job=job_id,
                        model=MODEL_ID,
                        revision=REVISION,
                        version=VERSION,
                    ),
                )
            data = read_upload(
                settings.upload_dir, document["storage_key"], document["sha256"], MAX_BYTES
            )
            pages = extract_document(document["filename"], data)
            chunks = chunk_document(
                document["id"], document["version"], document["filename"], pages
            )
            vectors = []
            for offset in range(0, len(chunks), 32):
                vectors.extend(embed([chunk.content for chunk in chunks[offset : offset + 32]]))
            with Session(engine) as db, db.begin():
                locked = one(
                    db,
                    """SELECT id FROM ingestion_jobs WHERE id=:id AND state='running'
                    AND lease_token=:token AND lease_until>clock_timestamp() FOR UPDATE""",
                    id=job_id,
                    token=token,
                )
                if locked is None:
                    return
                for chunk, vector in zip(chunks, vectors, strict=True):
                    db.execute(
                        text("""INSERT INTO document_chunks
                      (id,document_id,chunk_index,page_start,page_end,content,embedding,
                       embedding_model_version,chunker_version,metadata_json)
                      VALUES (:id,:doc,:ordinal,:page,:page,:content,CAST(:vector AS vector),
                        :version,:chunker,CAST(:metadata AS jsonb)) ON CONFLICT DO NOTHING"""),
                        dict(
                            id=chunk.id,
                            doc=document["id"],
                            ordinal=chunk.ordinal,
                            page=chunk.page,
                            content=chunk.content,
                            vector=json.dumps(validate_embedding(vector)),
                            version=VERSION,
                            chunker=chunk.chunker_version,
                            metadata=json.dumps(
                                {
                                    **asdict(chunk),
                                    "source_sha256": document["sha256"],
                                    "product_id": document["product_id"],
                                    "category": document["category"],
                                    "extractor_version": "local-document-1",
                                },
                                default=str,
                            ),
                        ),
                    )
                db.execute(
                    text("UPDATE documents SET status='ready',page_count=:pages WHERE id=:id"),
                    dict(id=document["id"], pages=len(pages)),
                )
                db.execute(
                    text("""UPDATE documents SET retired_at=now()
                    WHERE logical_document_key=:key AND version<:version AND retired_at IS NULL"""),
                    dict(key=document["logical_document_key"], version=document["version"]),
                )
                db.execute(
                    text("""UPDATE ingestion_jobs SET state='succeeded',ended_at=now(),
                    lease_token=NULL,lease_until=NULL WHERE id=:id"""),
                    dict(id=job_id),
                )
                db.execute(
                    text("UPDATE model_runs SET status='succeeded',ended_at=now() WHERE id=:id"),
                    dict(id=run_id),
                )
    except Exception as error:
        with Session(engine) as db, db.begin():
            owner = one(
                db,
                """SELECT id FROM ingestion_jobs WHERE id=:id AND state='running'
                AND lease_token=:token AND lease_until>clock_timestamp() FOR UPDATE""",
                id=job_id,
                token=token,
            )
            if owner is None:
                return
            fail_attempt(
                db,
                job_id,
                token,
                "document_processing_failed",
                permanent=isinstance(error, CsvProblem),
            )
            db.execute(
                text("UPDATE documents SET status='failed' WHERE ingestion_job_id=:id"),
                dict(id=job_id),
            )
            db.execute(
                text("""UPDATE model_runs SET status='failed',ended_at=now(),
                error_code='document_processing_failed' WHERE id=:id"""),
                dict(id=run_id),
            )
    finally:
        engine.dispose()
