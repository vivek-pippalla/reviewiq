"""Add the bounded review indexing job kind."""

from alembic import op

revision = "0009_review_index_jobs"
down_revision = "0008_evaluation"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE ingestion_jobs DROP CONSTRAINT ingestion_jobs_kind_check")
    op.execute(
        "ALTER TABLE ingestion_jobs ADD CONSTRAINT ingestion_jobs_kind_check "
        "CHECK (kind IN ('reviews_csv','tickets_csv','documents','enrichment','evaluation','review_index'))"
    )
    op.execute("ALTER TABLE ingestion_jobs ADD COLUMN result_count integer")
    op.execute(
        "ALTER TABLE ingestion_jobs ADD CONSTRAINT ingestion_jobs_result_count_nonnegative "
        "CHECK (result_count IS NULL OR result_count >= 0)"
    )
    op.execute("""
        CREATE UNIQUE INDEX uq_review_index_active
        ON ingestion_jobs(kind)
        WHERE kind='review_index' AND state IN ('queued','running','retry_wait')
    """)


def downgrade() -> None:
    op.execute("DROP INDEX uq_review_index_active")
    op.execute("ALTER TABLE ingestion_jobs DROP CONSTRAINT ingestion_jobs_result_count_nonnegative")
    op.execute("ALTER TABLE ingestion_jobs DROP COLUMN result_count")
    op.execute("ALTER TABLE ingestion_jobs DROP CONSTRAINT ingestion_jobs_kind_check")
    op.execute(
        "ALTER TABLE ingestion_jobs ADD CONSTRAINT ingestion_jobs_kind_check "
        "CHECK (kind IN ('reviews_csv','tickets_csv','documents','enrichment','evaluation'))"
    )
