"""Which browser asked, so that the hosted demo can show a visitor their own traces alone

The id is random, made by the page, and says nothing about who the visitor is (D11). It is
recorded only in demo mode; otherwise the column stays null.

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-14
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0006"
down_revision: str | Sequence[str] | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("traces", sa.Column("visitor_id", sa.Uuid))
    op.create_index("ix_traces_visitor_id", "traces", ["visitor_id"])


def downgrade() -> None:
    op.drop_index("ix_traces_visitor_id", table_name="traces")
    op.drop_column("traces", "visitor_id")
