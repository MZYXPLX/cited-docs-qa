"""The tables. Migrations 0002 to 0006 create them; keep them in step."""

import uuid
from datetime import datetime
from typing import Any

from pgvector.sqlalchemy import Vector
from sqlalchemy import BigInteger, Column, Computed, DateTime, ForeignKey, Table, Text, func, text
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    type_annotation_map = {str: Text}


# Who belongs to which group, and which groups may read each document (D16).
person_groups = Table(
    "person_groups",
    Base.metadata,
    Column("person_id", ForeignKey("people.id", ondelete="CASCADE"), primary_key=True),
    Column("group_id", ForeignKey("groups.id", ondelete="CASCADE"), primary_key=True),
)
document_groups = Table(
    "document_groups",
    Base.metadata,
    Column("document_id", ForeignKey("documents.id", ondelete="CASCADE"), primary_key=True),
    Column("group_id", ForeignKey("groups.id", ondelete="CASCADE"), primary_key=True),
)


class Group(Base):
    __tablename__ = "groups"

    id: Mapped[str] = mapped_column(primary_key=True)
    name: Mapped[str]
    position: Mapped[int]  # the order groups are listed in


class Person(Base):
    """A demo person (D12): there is no sign-in, so this says whose access applies, not who
    someone is."""

    __tablename__ = "people"

    id: Mapped[str] = mapped_column(primary_key=True)
    name: Mapped[str]
    is_admin: Mapped[bool] = mapped_column(default=False)
    is_service: Mapped[bool] = mapped_column(default=False)  # the eval and the command line
    slack_user_id: Mapped[str | None] = mapped_column(unique=True)

    groups: Mapped[list[Group]] = relationship(
        secondary=person_groups, order_by=Group.position, lazy="selectin"
    )


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, server_default=text("gen_random_uuid()")
    )
    title: Mapped[str]
    kind: Mapped[str]  # pdf, markdown, html or help-page
    source: Mapped[str] = mapped_column(unique=True)
    url: Mapped[str | None]
    attribution: Mapped[str | None]
    content: Mapped[str | None] = mapped_column(deferred=True)
    content_hash: Mapped[str | None]
    index_signature: Mapped[str | None]
    embedding_model: Mapped[str | None]
    embedding_tokens: Mapped[int | None]
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    extent_count: Mapped[int | None]
    status: Mapped[str]  # ready, processing or failed
    status_reason: Mapped[str | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    synced_at: Mapped[datetime | None]  # last read, changed or not
    updated_at: Mapped[datetime | None]  # when the text last changed
    # The folder or sitemap the document was last listed in; null for uploads and single files.
    origin: Mapped[str | None]

    chunks: Mapped[list["Chunk"]] = relationship(
        back_populates="document", order_by="Chunk.ordinal", passive_deletes=True
    )
    groups: Mapped[list[Group]] = relationship(
        secondary=document_groups, order_by=Group.position, passive_deletes=True
    )


class Chunk(Base):
    __tablename__ = "chunks"

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, server_default=text("gen_random_uuid()")
    )
    document_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"))
    ordinal: Mapped[int]
    text: Mapped[str]
    page: Mapped[int | None]
    heading_path: Mapped[str | None]
    start_offset: Mapped[int]
    end_offset: Mapped[int]
    token_count: Mapped[int]
    # The size is fixed by the migration; leaving it off here lets one model serve any size.
    embedding: Mapped[list[float]] = mapped_column(Vector(), deferred=True)
    search_vector: Mapped[str] = mapped_column(TSVECTOR, Computed(""), deferred=True)

    document: Mapped[Document] = relationship(back_populates="chunks")


class Trace(Base):
    """One question: what it cost and how long each stage took (rule 4)."""

    __tablename__ = "traces"

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, server_default=text("gen_random_uuid()")
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    question: Mapped[str]
    channel: Mapped[str]  # web, slack, cli or eval
    # Who asked; null for a Slack user who is not one of the people.
    person_id: Mapped[str | None] = mapped_column(ForeignKey("people.id", ondelete="SET NULL"))
    visitor_id: Mapped[uuid.UUID | None]  # which browser asked; recorded in demo mode alone
    outcome: Mapped[str]  # answered, unknown or error
    model: Mapped[str | None]
    embedding_model: Mapped[str]
    embed_tokens: Mapped[int] = mapped_column(default=0)
    input_tokens: Mapped[int] = mapped_column(default=0)
    output_tokens: Mapped[int] = mapped_column(default=0)
    cache_write_tokens: Mapped[int] = mapped_column(default=0)
    cache_read_tokens: Mapped[int] = mapped_column(default=0)
    embed_cost_usd: Mapped[float] = mapped_column(default=0)
    retrieve_cost_usd: Mapped[float] = mapped_column(default=0)
    generate_cost_usd: Mapped[float] = mapped_column(default=0)
    check_cost_usd: Mapped[float] = mapped_column(default=0)
    embed_ms: Mapped[float] = mapped_column(default=0)
    retrieve_ms: Mapped[float] = mapped_column(default=0)
    generate_ms: Mapped[float] = mapped_column(default=0)
    check_ms: Mapped[float] = mapped_column(default=0)
    retrieved_chunks: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list)


class SavedAnswerSettings(Base):
    """What was saved on the Settings screen. One row at most; without it the configuration
    applies."""

    __tablename__ = "answer_settings"

    id: Mapped[int] = mapped_column(primary_key=True)  # always 1
    model: Mapped[str]
    confidence_threshold: Mapped[float]
    # A threshold only means something for the embedding model it was chosen with.
    embedding_model: Mapped[str]
    top_k: Mapped[int]
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
