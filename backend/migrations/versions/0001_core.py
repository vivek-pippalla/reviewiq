"""Create the Phase 2 PostgreSQL core."""

from alembic import op

revision = "0001_core"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE users (
            id uuid PRIMARY KEY, email varchar(254) NOT NULL UNIQUE,
            password_hash text NOT NULL, role varchar(16) NOT NULL,
            is_active boolean NOT NULL DEFAULT true,
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT users_email_normalized CHECK (email = lower(trim(email)) AND email <> ''),
            CONSTRAINT users_role CHECK (role IN ('admin','analyst','support'))
        )
    """)
    op.execute("""
        CREATE TABLE products (
            id uuid PRIMARY KEY, external_product_id varchar(128) NOT NULL,
            name varchar(200) NOT NULL, category varchar(100), description text,
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT products_external_id UNIQUE (external_product_id),
            CONSTRAINT products_text CHECK (
                btrim(name) <> '' AND btrim(external_product_id) <> ''
            )
        )
    """)
    op.execute("CREATE INDEX ix_products_category ON products (category)")
    op.execute("""
        CREATE TABLE audit_events (
            id uuid PRIMARY KEY, actor_id uuid REFERENCES users(id),
            event_type varchar(64) NOT NULL, entity_type varchar(64) NOT NULL,
            entity_id uuid NOT NULL, request_id varchar(64) NOT NULL,
            previous_state jsonb, next_state jsonb, metadata_json jsonb,
            occurred_at timestamptz NOT NULL DEFAULT now()
        )
    """)
    op.execute(
        "CREATE INDEX ix_audit_entity_time ON audit_events (entity_type, entity_id, occurred_at)"
    )
    op.execute("CREATE INDEX ix_audit_request ON audit_events (request_id)")
    op.execute("""
        CREATE FUNCTION prevent_audit_mutation() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'Audit events are append-only';
        END;
        $$
    """)
    op.execute("""
        CREATE TRIGGER audit_append_only BEFORE UPDATE OR DELETE OR TRUNCATE ON audit_events
        FOR EACH STATEMENT EXECUTE FUNCTION prevent_audit_mutation()
    """)
    op.execute("""
        CREATE TABLE model_runs (
            id uuid PRIMARY KEY, run_granularity varchar(16) NOT NULL,
            task varchar(64) NOT NULL, request_id varchar(64) NOT NULL, job_id uuid,
            retry_of_model_run_id uuid REFERENCES model_runs(id),
            provider varchar(64), model_name varchar(200) NOT NULL, model_version varchar(200),
            pipeline_version varchar(200) NOT NULL, artifact_hash varchar(64), dataset_hash varchar(64),
            prompt_version varchar(200), prompt_hash varchar(64),
            input_tokens integer, output_tokens integer, latency_ms integer,
            status varchar(16) NOT NULL, error_code varchar(64), error_detail_redacted varchar(512),
            started_at timestamptz NOT NULL DEFAULT now(), ended_at timestamptz,
            CONSTRAINT model_runs_granularity CHECK (run_granularity IN ('batch','llm_call')),
            CONSTRAINT model_runs_status CHECK (status IN ('started','succeeded','failed','timeout')),
            CONSTRAINT model_runs_model_name CHECK (btrim(model_name) <> ''),
            CONSTRAINT model_runs_llm_lineage CHECK (
                run_granularity <> 'llm_call' OR (
                    provider IS NOT NULL AND btrim(provider) <> '' AND
                    prompt_version IS NOT NULL AND btrim(prompt_version) <> '' AND
                    prompt_hash IS NOT NULL AND prompt_hash ~ '^[0-9A-Fa-f]{64}$'
                )
            ),
            CONSTRAINT model_runs_nonnegative CHECK (
                input_tokens >= 0 AND output_tokens >= 0 AND latency_ms >= 0
            ),
            CONSTRAINT model_runs_order CHECK (ended_at >= started_at),
            CONSTRAINT model_runs_not_self_retry CHECK (retry_of_model_run_id <> id)
        )
    """)
    op.execute("CREATE INDEX ix_model_runs_request ON model_runs (request_id)")
    op.execute("CREATE INDEX ix_model_runs_job ON model_runs (job_id)")
    op.execute("CREATE INDEX ix_model_runs_model ON model_runs (task, model_name, model_version)")
    op.execute("CREATE INDEX ix_model_runs_time ON model_runs (started_at)")


def downgrade() -> None:
    op.drop_table("model_runs")
    op.drop_table("audit_events")
    op.execute("DROP FUNCTION prevent_audit_mutation()")
    op.drop_table("products")
    op.drop_table("users")
