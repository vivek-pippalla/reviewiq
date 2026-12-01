"""P5 immutable document versions, indexed citation chunks and retrieval evidence."""

from alembic import op

revision = "0004_documents"
down_revision = "0003_enrichment"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
    CREATE TABLE documents (
      id uuid PRIMARY KEY, logical_document_key varchar(128) NOT NULL,
      ingestion_job_id uuid NOT NULL UNIQUE REFERENCES ingestion_jobs(id),
      product_id uuid REFERENCES products(id), category varchar(32) NOT NULL
        CHECK(category IN ('manual','policy','warranty','troubleshooting','faq')),
      filename varchar(255) NOT NULL, storage_key varchar(64) NOT NULL,
      sha256 char(64) NOT NULL, version integer NOT NULL CHECK(version>0),
      is_approved boolean NOT NULL DEFAULT false,
      status varchar(16) NOT NULL DEFAULT 'queued'
        CHECK(status IN ('queued','extracting','chunking','embedding','ready','failed')),
      effective_at timestamptz, expires_at timestamptz, page_count integer,
      uploaded_by uuid NOT NULL REFERENCES users(id), created_at timestamptz NOT NULL DEFAULT now(),
      retired_at timestamptz, UNIQUE(logical_document_key,version),
      CHECK(expires_at IS NULL OR effective_at IS NULL OR expires_at>effective_at)
    )
    """)
    op.execute("CREATE INDEX ix_documents_sha ON documents(sha256)")
    op.execute("""
    CREATE TABLE document_chunks (
      id uuid PRIMARY KEY, document_id uuid NOT NULL REFERENCES documents(id),
      chunk_index integer NOT NULL CHECK(chunk_index>=0), page_start integer, page_end integer,
      content text NOT NULL CHECK(btrim(content)<>''), embedding vector(384) NOT NULL,
      fts tsvector GENERATED ALWAYS AS (to_tsvector('english',content)) STORED,
      embedding_model_version varchar(200) NOT NULL, chunker_version varchar(100) NOT NULL,
      metadata_json jsonb NOT NULL, created_at timestamptz NOT NULL DEFAULT now(),
      UNIQUE(document_id,chunk_index),
      CHECK((page_start IS NULL AND page_end IS NULL) OR
        (page_start IS NOT NULL AND page_end IS NOT NULL AND page_start>0 AND page_end>=page_start))
    )
    """)
    op.execute("CREATE INDEX ix_document_chunks_fts ON document_chunks USING gin(fts)")
    op.execute(
        "CREATE INDEX ix_document_chunks_vector ON document_chunks USING hnsw(embedding vector_cosine_ops)"
    )
    op.execute("""
    CREATE TABLE retrieval_runs (
      id uuid PRIMARY KEY, request_id varchar(64) NOT NULL,
      requested_by uuid NOT NULL REFERENCES users(id), config_version varchar(200) NOT NULL,
      scope jsonb NOT NULL, status varchar(32) NOT NULL,
      hits jsonb NOT NULL, created_at timestamptz NOT NULL DEFAULT now()
    )
    """)


def downgrade() -> None:
    op.drop_table("retrieval_runs")
    op.drop_table("document_chunks")
    op.drop_table("documents")
