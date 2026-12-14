"""The `documents` and `chunks` tables. Migration 0002 creates them; keep the two in step."""

import uuid
from datetime import datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import BigInteger, Computed, ForeignKey, Text, func, text
from sqlalchemy.dialects.postgresql import TSVECTOR
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    type_annotation_map = {str: Text}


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
    synced_at: Mapped[datetime | None]

    chunks: Mapped[list["Chunk"]] = relationship(
        back_populates="document", order_by="Chunk.ordinal", passive_deletes=True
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
