"""Rebuildable Phase 6 review search index."""

from alembic import op

revision = "0005_review_search"
down_revision = "0004_documents"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""CREATE TABLE review_search_index (
        review_id uuid PRIMARY KEY REFERENCES reviews(id),
        embedding vector(384) NOT NULL, content text NOT NULL,
        fts tsvector GENERATED ALWAYS AS (to_tsvector('english',content)) STORED,
        embedding_model_version varchar(250) NOT NULL,
        indexed_at timestamptz NOT NULL DEFAULT now())""")
    op.execute("CREATE INDEX ix_review_search_fts ON review_search_index USING gin(fts)")
    op.execute(
        "CREATE INDEX ix_review_search_vector ON review_search_index USING hnsw(embedding vector_cosine_ops)"
    )


def downgrade() -> None:
    op.drop_table("review_search_index")
