"""Add the Phase 3 ingestion ledger and source records."""

from alembic import op

revision = "0002_ingestion"
down_revision = "0001_core"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE ingestion_jobs (
          id uuid PRIMARY KEY, kind varchar(32) NOT NULL, source_system varchar(64) NOT NULL,
          state varchar(16) NOT NULL DEFAULT 'queued',
          parent_job_id uuid REFERENCES ingestion_jobs(id),
          file_hash char(64), job_variant varchar(32) NOT NULL DEFAULT 'initial',
          storage_key varchar(64), requested_by uuid NOT NULL REFERENCES users(id),
          request_id varchar(64) NOT NULL, attempt integer NOT NULL DEFAULT 0,
          attempt_in_cycle integer NOT NULL DEFAULT 0, lease_token uuid, lease_until timestamptz,
          dispatch_at timestamptz NOT NULL DEFAULT now(),
          input_count integer, accepted_count integer, rejected_count integer,
          duplicate_count integer, conflict_count integer, last_error_code varchar(64),
          created_at timestamptz NOT NULL DEFAULT now(), started_at timestamptz, ended_at timestamptz,
          UNIQUE (kind, source_system, file_hash, job_variant), UNIQUE (id, kind),
          CHECK (kind IN ('reviews_csv','tickets_csv','documents','enrichment','evaluation')),
          CHECK (state IN ('queued','running','retry_wait','succeeded','partial','failed','cancelled')),
          CHECK (attempt >= attempt_in_cycle AND attempt_in_cycle BETWEEN 0 AND 3),
          CHECK ((state = 'running') = (lease_until IS NOT NULL AND lease_token IS NOT NULL)),
          CHECK ((lease_until IS NULL) = (lease_token IS NULL)),
          CHECK (input_count >= 0 AND accepted_count >= 0 AND rejected_count >= 0
                 AND duplicate_count >= 0 AND conflict_count >= 0),
          CHECK (kind <> 'evaluation' OR (
            source_system = 'internal' AND file_hash IS NULL AND state <> 'partial'
            AND input_count IS NULL AND accepted_count IS NULL AND rejected_count IS NULL
            AND duplicate_count IS NULL AND conflict_count IS NULL)),
          CHECK (kind NOT IN ('reviews_csv','tickets_csv') OR (
            file_hash IS NOT NULL AND storage_key IS NOT NULL AND input_count IS NOT NULL
            AND accepted_count IS NOT NULL AND rejected_count IS NOT NULL
            AND duplicate_count IS NOT NULL AND conflict_count IS NOT NULL
            AND accepted_count + rejected_count + duplicate_count + conflict_count <= input_count
            AND (state NOT IN ('succeeded','partial') OR
              accepted_count + rejected_count + duplicate_count + conflict_count = input_count)
            AND (state <> 'succeeded' OR rejected_count + conflict_count = 0)))
        )
    """)
    op.execute("CREATE INDEX ix_ingestion_jobs_state ON ingestion_jobs(state, created_at)")
    op.execute("CREATE INDEX ix_ingestion_jobs_dispatch ON ingestion_jobs(state, dispatch_at)")
    op.execute("CREATE INDEX ix_ingestion_jobs_parent ON ingestion_jobs(parent_job_id)")
    op.create_foreign_key(
        "fk_model_runs_ingestion_job", "model_runs", "ingestion_jobs", ["job_id"], ["id"]
    )
    op.execute("""
        CREATE TABLE ingestion_request_keys (
          requested_by uuid NOT NULL REFERENCES users(id), kind varchar(32) NOT NULL,
          request_key varchar(128) NOT NULL, job_id uuid NOT NULL,
          PRIMARY KEY (requested_by, kind, request_key),
          FOREIGN KEY (job_id, kind) REFERENCES ingestion_jobs(id, kind)
        )
    """)
    op.execute("""
        CREATE TABLE ingestion_job_records (
          job_id uuid NOT NULL, job_kind varchar(32) NOT NULL, row_number integer NOT NULL CHECK (row_number > 0),
          source_id varchar(128), outcome varchar(16) NOT NULL,
          error_code varchar(64), record_id uuid,
          PRIMARY KEY (job_id, row_number),
          FOREIGN KEY (job_id, job_kind) REFERENCES ingestion_jobs(id, kind),
          CHECK (job_kind IN ('reviews_csv','tickets_csv')),
          CHECK (outcome IN ('accepted','rejected','duplicate','conflict'))
        )
    """)
    op.execute(
        "CREATE INDEX ix_ingestion_records_outcome ON ingestion_job_records(job_id, outcome)"
    )
    op.execute("""
        CREATE TABLE reviews (
          id uuid PRIMARY KEY, source_system varchar(64) NOT NULL,
          external_review_id varchar(128) NOT NULL, product_id uuid NOT NULL REFERENCES products(id),
          raw_text text NOT NULL, rating smallint NOT NULL CHECK (rating BETWEEN 1 AND 5),
          reviewed_at timestamptz, source_label varchar(128), ingestion_job_id uuid NOT NULL REFERENCES ingestion_jobs(id),
          raw_hash char(64) NOT NULL, content_hash char(64) NOT NULL,
          created_at timestamptz NOT NULL DEFAULT now(),
          UNIQUE (source_system, external_review_id)
        )
    """)
    op.execute("CREATE INDEX ix_reviews_product_time ON reviews(product_id, reviewed_at)")
    op.execute("""
        CREATE TABLE support_tickets (
          id uuid PRIMARY KEY, source_system varchar(64) NOT NULL,
          external_ticket_id varchar(128), api_idempotency_key varchar(128),
          product_id uuid NOT NULL REFERENCES products(id), raw_text text NOT NULL,
          order_reference varchar(128), source_created_at timestamptz,
          mock_order_id uuid, issue_category varchar(100), ingestion_job_id uuid REFERENCES ingestion_jobs(id),
          raw_hash char(64) NOT NULL, content_hash char(64) NOT NULL,
          status varchar(32) NOT NULL DEFAULT 'open', version integer NOT NULL DEFAULT 1,
          created_by uuid NOT NULL REFERENCES users(id),
          created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
          CHECK (version > 0),
          CHECK (status IN ('open','classified','draft_pending','awaiting_approval',
                            'approved','rejected','needs_manual_handling')),
          UNIQUE (source_system, external_ticket_id),
          UNIQUE (source_system, created_by, api_idempotency_key)
        )
    """)
    op.execute(
        "CREATE INDEX ix_support_tickets_product_time ON support_tickets(product_id, created_at)"
    )


def downgrade() -> None:
    op.drop_table("support_tickets")
    op.drop_table("reviews")
    op.drop_table("ingestion_job_records")
    op.drop_table("ingestion_request_keys")
    op.drop_constraint("fk_model_runs_ingestion_job", "model_runs", type_="foreignkey")
    op.drop_table("ingestion_jobs")
