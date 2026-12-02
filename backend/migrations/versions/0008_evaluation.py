"""Add the linked Phase 8 evaluation run ledger."""

from alembic import op

revision = "0008_evaluation"
down_revision = "0007_phase_merge"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""CREATE TABLE evaluation_runs (
      id uuid PRIMARY KEY,
      job_id uuid NOT NULL UNIQUE REFERENCES ingestion_jobs(id),
      job_kind varchar(32) NOT NULL DEFAULT 'evaluation' CHECK(job_kind='evaluation'),
      suite_name varchar(100) NOT NULL,
      suite_version varchar(64) NOT NULL,
      dataset_hash char(64) NOT NULL CHECK(dataset_hash ~ '^[0-9a-f]{64}$'),
      config_hash char(64) NOT NULL CHECK(config_hash ~ '^[0-9a-f]{64}$'),
      model_hash char(64) NOT NULL CHECK(model_hash ~ '^[0-9a-f]{64}$'),
      prompt_hashes jsonb NOT NULL DEFAULT '{}'::jsonb,
      state varchar(16) NOT NULL DEFAULT 'queued'
        CHECK(state IN ('queued','running','retry_wait','succeeded','failed','cancelled')),
      metrics jsonb,
      case_count integer,
      passed_count integer,
      failed_count integer,
      environment jsonb,
      error_code varchar(64),
      requested_by uuid NOT NULL REFERENCES users(id),
      request_id varchar(64) NOT NULL,
      created_at timestamptz NOT NULL DEFAULT now(),
      started_at timestamptz,
      ended_at timestamptz,
      FOREIGN KEY (job_id,job_kind) REFERENCES ingestion_jobs(id,kind),
      CHECK ((case_count IS NULL OR case_count >= 0)
        AND (passed_count IS NULL OR passed_count >= 0)
        AND (failed_count IS NULL OR failed_count >= 0)),
      CHECK ((case_count IS NULL AND passed_count IS NULL AND failed_count IS NULL)
        OR (case_count IS NOT NULL AND passed_count IS NOT NULL AND failed_count IS NOT NULL
          AND passed_count + failed_count <= case_count)),
      CHECK (state <> 'succeeded' OR (metrics IS NOT NULL AND environment IS NOT NULL
        AND case_count IS NOT NULL AND passed_count IS NOT NULL AND failed_count IS NOT NULL
        AND passed_count + failed_count = case_count)),
      CHECK (ended_at IS NULL OR started_at IS NOT NULL),
      CHECK (ended_at IS NULL OR ended_at >= started_at)
    )""")
    op.execute("""CREATE UNIQUE INDEX uq_evaluation_active_suite
      ON evaluation_runs(suite_name,dataset_hash,config_hash,model_hash)
      WHERE state IN ('queued','running','retry_wait')""")
    op.execute(
        "CREATE INDEX ix_evaluation_suite_time ON evaluation_runs(suite_name,created_at DESC)"
    )
    op.execute("CREATE INDEX ix_evaluation_job_state ON evaluation_runs(job_id,state)")


def downgrade() -> None:
    op.drop_table("evaluation_runs")
