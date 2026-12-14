"""Documents and chunks

Access control comes in M4. It will hang off `documents.id` (a table of which groups may read a
document), and search filters inside SQL, so nothing here needs to change shape.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-14
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects import postgresql

from app.config import get_settings

revision: str = "0002"
down_revision: str | Sequence[str] | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Headings weigh more than body text in full-text ranking.
SEARCH_VECTOR = (
    "setweight(to_tsvector('english', coalesce(heading_path, '')), 'A') || "
    "setweight(to_tsvector('english', text), 'B')"
)


def upgrade() -> None:
    op.create_table(
        "documents",
        sa.Column("id", sa.Uuid, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("title", sa.Text, nullable=False),
        sa.Column("kind", sa.Text, nullable=False),
        # File path or page address: what makes a re-ingest an update rather than a copy.
        sa.Column("source", sa.Text, nullable=False, unique=True),
        # Public address to link to, and the credit line its licence asks for.
        sa.Column("url", sa.Text),
        sa.Column("attribution", sa.Text),
        # The extracted text. Every chunk is a verbatim slice of it.
        sa.Column("content", sa.Text),
        sa.Column("content_hash", sa.Text),
        # Embedding model and chunk sizes used; a change means the document is indexed again.
        sa.Column("index_signature", sa.Text),
        sa.Column("embedding_model", sa.Text),
        sa.Column("embedding_tokens", sa.Integer),
        sa.Column("size_bytes", sa.BigInteger, nullable=False),
        # Pages for a PDF, sections for everything else.
        sa.Column("extent_count", sa.Integer),
        sa.Column("status", sa.Text, nullable=False),
        sa.Column("status_reason", sa.Text),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column("synced_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint(
            "kind IN ('pdf', 'markdown', 'html', 'help-page')", name="ck_documents_kind"
        ),
        sa.CheckConstraint(
            "status IN ('ready', 'processing', 'failed')", name="ck_documents_status"
        ),
    )

    op.create_table(
        "chunks",
        sa.Column("id", sa.Uuid, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column(
            "document_id",
            sa.Uuid,
            sa.ForeignKey("documents.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("ordinal", sa.Integer, nullable=False),
        sa.Column("text", sa.Text, nullable=False),
        sa.Column("page", sa.Integer),
        sa.Column("heading_path", sa.Text),
        # Character offsets into documents.content.
        sa.Column("start_offset", sa.Integer, nullable=False),
        sa.Column("end_offset", sa.Integer, nullable=False),
        sa.Column("token_count", sa.Integer, nullable=False),
        sa.Column("embedding", Vector(get_settings().embedding_dim), nullable=False),
        sa.Column("search_vector", postgresql.TSVECTOR, sa.Computed(SEARCH_VECTOR, persisted=True)),
        sa.UniqueConstraint("document_id", "ordinal", name="uq_chunks_document_ordinal"),
        sa.CheckConstraint(
            "start_offset >= 0 AND end_offset > start_offset", name="ck_chunks_offsets"
        ),
    )
    op.create_index(
        "ix_chunks_embedding",
        "chunks",
        ["embedding"],
        postgresql_using="hnsw",
        postgresql_ops={"embedding": "vector_cosine_ops"},
    )
    op.create_index("ix_chunks_search_vector", "chunks", ["search_vector"], postgresql_using="gin")


def downgrade() -> None:
    op.drop_table("chunks")
    op.drop_table("documents")
