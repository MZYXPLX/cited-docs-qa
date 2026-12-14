"""Traces: what each question cost and how long each stage took

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-14
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003"
down_revision: str | Sequence[str] | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

STAGES = ("embed", "retrieve", "generate", "check")
TOKENS = (
    "embed_tokens",
    "input_tokens",
    "output_tokens",
    "cache_write_tokens",
    "cache_read_tokens",
)


def upgrade() -> None:
    op.create_table(
        "traces",
        sa.Column("id", sa.Uuid, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column("question", sa.Text, nullable=False),
        sa.Column("channel", sa.Text, nullable=False),
        sa.Column("outcome", sa.Text, nullable=False),
        # The model that wrote the answer, or null when none was asked.
        sa.Column("model", sa.Text),
        sa.Column("embedding_model", sa.Text, nullable=False),
        *(sa.Column(name, sa.Integer, nullable=False, server_default="0") for name in TOKENS),
        *(
            sa.Column(f"{stage}_cost_usd", sa.Double, nullable=False, server_default="0")
            for stage in STAGES
        ),
        *(
            sa.Column(f"{stage}_ms", sa.Double, nullable=False, server_default="0")
            for stage in STAGES
        ),
        # The passages the search brought back, closest first: chunk id, document title, page,
        # heading and whether the answer cites it. A copy, so that a trace still reads after its
        # document has been indexed again.
        sa.Column(
            "retrieved_chunks",
            postgresql.JSONB,
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.CheckConstraint("channel IN ('web', 'slack', 'cli', 'eval')", name="ck_traces_channel"),
        sa.CheckConstraint("outcome IN ('answered', 'unknown', 'error')", name="ck_traces_outcome"),
    )
    op.create_index("ix_traces_created_at", "traces", ["created_at"])


def downgrade() -> None:
    op.drop_table("traces")
