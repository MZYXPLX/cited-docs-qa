"""Access by group, and freshness: who may read what, where each document was listed, and when
its text last changed

People, groups and the documents each group may read (D12, D16). The people are demo people
at Corvale Freight, not accounts: there is no sign-in. A document with no group is read by no
one. Every document already here joins "Everyone", as new ones do.

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-14
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005"
down_revision: str | Sequence[str] | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

GROUPS = (
    ("everyone", "Everyone"),
    ("drivers", "Drivers"),
    ("managers", "Depot managers"),
    ("people", "People team"),
    ("it", "IT"),
)
ALL = tuple(group_id for group_id, _ in GROUPS)

# id, name, administrator, groups. "eval" is not a person: the eval and the command line ask
# as it, and it reads everything that has a group.
PEOPLE = (
    ("sam", "Sam Okafor", False, ("everyone", "drivers")),
    ("elena", "Elena Marsh", False, ("everyone", "drivers", "managers")),
    ("ruth", "Ruth Kamara", False, ("everyone", "people")),
    ("tom", "Tom Whitaker", False, ("everyone",)),
    ("mei", "Mei Foster", True, ALL),
    ("eval", "Evaluation and command line", False, ALL),
)


def upgrade() -> None:
    groups = op.create_table(
        "groups",
        sa.Column("id", sa.Text, primary_key=True),
        sa.Column("name", sa.Text, nullable=False),
        sa.Column("position", sa.Integer, nullable=False),
    )
    people = op.create_table(
        "people",
        sa.Column("id", sa.Text, primary_key=True),
        sa.Column("name", sa.Text, nullable=False),
        sa.Column("is_admin", sa.Boolean, nullable=False, server_default=sa.false()),
        # Left out of the demo switcher.
        sa.Column("is_service", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("slack_user_id", sa.Text, unique=True),
    )
    person_groups = op.create_table(
        "person_groups",
        sa.Column(
            "person_id", sa.Text, sa.ForeignKey("people.id", ondelete="CASCADE"), primary_key=True
        ),
        sa.Column(
            "group_id", sa.Text, sa.ForeignKey("groups.id", ondelete="CASCADE"), primary_key=True
        ),
    )
    # Searched by document on every question, so the key starts with the document.
    op.create_table(
        "document_groups",
        sa.Column(
            "document_id",
            sa.Uuid,
            sa.ForeignKey("documents.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "group_id", sa.Text, sa.ForeignKey("groups.id", ondelete="CASCADE"), primary_key=True
        ),
    )

    op.bulk_insert(
        groups,
        [
            {"id": group_id, "name": name, "position": position}
            for position, (group_id, name) in enumerate(GROUPS)
        ],
    )
    op.bulk_insert(
        people,
        [
            {"id": pid, "name": name, "is_admin": admin, "is_service": pid == "eval"}
            for pid, name, admin, _ in PEOPLE
        ],
    )
    op.bulk_insert(
        person_groups,
        [{"person_id": pid, "group_id": g} for pid, _, _, member_of in PEOPLE for g in member_of],
    )
    op.execute("INSERT INTO document_groups SELECT id, 'everyone' FROM documents")

    # Who asked. Null for a Slack user who is not one of the people, and for older traces.
    op.add_column(
        "traces",
        sa.Column("person_id", sa.Text, sa.ForeignKey("people.id", ondelete="SET NULL")),
    )
    op.create_index("ix_traces_person_id", "traces", ["person_id"])

    # The folder or sitemap a document was last listed in, so that a sync can remove what is
    # no longer there. Null for uploads and single files, which no sync removes.
    op.add_column("documents", sa.Column("origin", sa.Text))
    op.create_index("ix_documents_origin", "documents", ["origin"])
    # When the text last changed, as against `synced_at`, when it was last read.
    op.add_column("documents", sa.Column("updated_at", sa.DateTime(timezone=True)))
    op.execute("UPDATE documents SET updated_at = synced_at WHERE content IS NOT NULL")


def downgrade() -> None:
    op.drop_column("documents", "updated_at")
    op.drop_index("ix_documents_origin", table_name="documents")
    op.drop_column("documents", "origin")
    op.drop_index("ix_traces_person_id", table_name="traces")
    op.drop_column("traces", "person_id")
    op.drop_table("document_groups")
    op.drop_table("person_groups")
    op.drop_table("people")
    op.drop_table("groups")
