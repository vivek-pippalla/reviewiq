"""P4C derived annotations and enrichment targets on the existing job ledger."""

from alembic import op

revision = "0003_enrichment"
down_revision = "0002_ingestion"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE model_runs ADD COLUMN metadata_json jsonb")
    op.execute("""
        ALTER TABLE ingestion_jobs
          ADD COLUMN review_id uuid REFERENCES reviews(id),
          ADD COLUMN pipeline_version varchar(200),
          ADD COLUMN result_version integer,
          ADD COLUMN component_state jsonb NOT NULL DEFAULT '{}',
          ADD CONSTRAINT enrichment_target CHECK (kind <> 'enrichment' OR (
            review_id IS NOT NULL AND pipeline_version IS NOT NULL
            AND btrim(pipeline_version) <> '' AND result_version IS NOT NULL AND result_version > 0)),
          ADD CONSTRAINT enrichment_version UNIQUE (review_id,pipeline_version,result_version)
    """)
    op.execute("""CREATE UNIQUE INDEX uq_active_enrichment ON ingestion_jobs(review_id,pipeline_version)
        WHERE kind='enrichment' AND state IN ('queued','running','retry_wait')""")
    op.execute("""
        CREATE TABLE review_predictions (
          id uuid PRIMARY KEY, review_id uuid NOT NULL REFERENCES reviews(id),
          job_id uuid NOT NULL REFERENCES ingestion_jobs(id), pipeline_version varchar(200) NOT NULL,
          result_version integer NOT NULL CHECK(result_version>0),
          bilstm_model_run_id uuid REFERENCES model_runs(id), absa_model_run_id uuid REFERENCES model_runs(id),
          status varchar(16) NOT NULL CHECK(status IN ('succeeded','unavailable')),
          native_label varchar(8) CHECK(native_label IN ('positive','negative')),
          model_score double precision CHECK(model_score BETWEEN 0 AND 1),
          resolved_label varchar(8) CHECK(resolved_label IN ('positive','negative','mixed')),
          provenance jsonb NOT NULL, processed_at timestamptz NOT NULL DEFAULT now(),
          UNIQUE(review_id,pipeline_version,result_version),
          CHECK ((status='succeeded' AND native_label IS NOT NULL AND model_score IS NOT NULL
            AND resolved_label IS NOT NULL AND bilstm_model_run_id IS NOT NULL)
            OR (status='unavailable' AND native_label IS NULL AND model_score IS NULL AND resolved_label IS NULL))
        )
    """)
    op.execute("""
        CREATE TABLE review_aspects (
          id uuid PRIMARY KEY, review_id uuid NOT NULL REFERENCES reviews(id),
          model_run_id uuid NOT NULL REFERENCES model_runs(id), pipeline_version varchar(200) NOT NULL,
          result_version integer NOT NULL CHECK(result_version>0), aspect_key varchar(200) NOT NULL,
          sentiment varchar(8) NOT NULL CHECK(sentiment IN ('positive','negative','neutral','mixed')),
          category_key varchar(200), mapping_version varchar(200),
          CHECK(btrim(aspect_key)<>''), UNIQUE(review_id,pipeline_version,result_version,aspect_key)
        )
    """)
    op.execute("""
        CREATE TABLE review_aspect_evidence (
          id uuid PRIMARY KEY, review_aspect_id uuid NOT NULL REFERENCES review_aspects(id),
          ordinal integer NOT NULL CHECK(ordinal>=0), raw_mention text NOT NULL,
          evidence_text text NOT NULL, span_start integer, span_end integer,
          polarity varchar(8) NOT NULL CHECK(polarity IN ('positive','negative','neutral')),
          model_run_id uuid NOT NULL REFERENCES model_runs(id), UNIQUE(review_aspect_id,ordinal),
          CHECK ((span_start IS NULL AND span_end IS NULL) OR
            (span_start IS NOT NULL AND span_end IS NOT NULL AND span_start>=0 AND span_end>span_start))
        )
    """)
    op.execute("""
        CREATE TABLE review_summaries (
          id uuid PRIMARY KEY, review_id uuid NOT NULL REFERENCES reviews(id),
          job_id uuid NOT NULL REFERENCES ingestion_jobs(id), pipeline_version varchar(200) NOT NULL,
          result_version integer NOT NULL CHECK(result_version>0), summary_text text NOT NULL,
          model_run_id uuid REFERENCES model_runs(id), fallback_reason varchar(64),
          status varchar(16) NOT NULL CHECK(status IN ('succeeded','passthrough','unavailable','failed')),
          provenance jsonb NOT NULL, created_at timestamptz NOT NULL DEFAULT now(),
          UNIQUE(review_id,pipeline_version,result_version),
          CHECK(btrim(summary_text)<>'' AND char_length(summary_text)<=20000),
          CHECK ((status='succeeded' AND model_run_id IS NOT NULL)
            OR (status<>'succeeded' AND model_run_id IS NULL))
        )
    """)
    op.execute("""CREATE FUNCTION prevent_nlp_mutation() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN RAISE EXCEPTION 'Source reviews and finalized NLP annotations are immutable'; END; $$""")
    for table in (
        "reviews",
        "review_predictions",
        "review_aspects",
        "review_aspect_evidence",
        "review_summaries",
    ):
        op.execute(
            f"CREATE TRIGGER immutable_nlp BEFORE UPDATE OR DELETE OR TRUNCATE ON {table} "
            "FOR EACH STATEMENT EXECUTE FUNCTION prevent_nlp_mutation()"
        )


def downgrade() -> None:
    op.execute("DROP TRIGGER immutable_nlp ON reviews")
    for table in (
        "review_summaries",
        "review_aspect_evidence",
        "review_aspects",
        "review_predictions",
    ):
        op.drop_table(table)
    op.execute("DROP FUNCTION prevent_nlp_mutation()")
    op.execute("DROP INDEX uq_active_enrichment")
    op.execute(
        "ALTER TABLE ingestion_jobs DROP CONSTRAINT enrichment_target, "
        "DROP CONSTRAINT enrichment_version, DROP COLUMN component_state, "
        "DROP COLUMN result_version, DROP COLUMN pipeline_version, DROP COLUMN review_id"
    )
    op.execute("ALTER TABLE model_runs DROP COLUMN metadata_json")
