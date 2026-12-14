"""Store a loaded document: chunk it, embed it and replace what was there before."""

import logging
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal

from sqlalchemy import Engine, delete, select
from sqlalchemy.orm import Session

from app.chunking import CHUNKER_VERSION, ChunkSpan, chunk_document
from app.config import Settings
from app.embeddings import Embedder
from app.loaders.base import LoadedDocument, LoaderError
from app.models import Chunk, Document

logger = logging.getLogger(__name__)

Status = Literal["added", "updated", "unchanged", "failed"]


@dataclass(frozen=True)
class Outcome:
    source: str
    status: Status
    chunks: int = 0
    tokens: int = 0  # embedding tokens billed
    reason: str | None = None


class Ingestor:
    def __init__(self, engine: Engine, embedder: Embedder, settings: Settings) -> None:
        self._engine = engine
        self._embedder = embedder
        self._settings = settings

    @property
    def index_signature(self) -> str:
        s = self._settings
        return (
            f"{self._embedder.model}/{self._embedder.dimension}/chunks-{CHUNKER_VERSION}:"
            f"{s.chunk_target_tokens}:{s.chunk_max_tokens}:{s.chunk_overlap_tokens}"
        )

    def ingest(self, loaded: LoadedDocument) -> Outcome:
        """Index one document, unless the same text is already indexed the same way.

        A failure is recorded on the document and does not raise. Passages from the last good
        read stay searchable until a new read succeeds.
        """
        with Session(self._engine) as session:
            document = self._find(session, loaded.source)
            if (
                document is not None
                and document.status == "ready"
                and document.content_hash == loaded.content_hash
                and document.index_signature == self.index_signature
            ):
                document.synced_at = datetime.now(UTC)
                session.commit()
                return Outcome(loaded.source, "unchanged")

            is_new = document is None
            if document is None:
                document = Document(
                    source=loaded.source,
                    title=loaded.title,
                    kind=loaded.kind,
                    size_bytes=loaded.size_bytes,
                )
                session.add(document)
            document.status = "processing"
            document.status_reason = None
            session.commit()

            try:
                chunks, tokens = self._replace(session, document, loaded)
            except Exception as error:
                session.rollback()
                logger.debug("Could not index %s", loaded.source, exc_info=True)
                reason = str(error) or type(error).__name__
                document.status, document.status_reason = "failed", reason[:500]
                session.commit()
                return Outcome(loaded.source, "failed", reason=reason[:500])

            return Outcome(loaded.source, "added" if is_new else "updated", chunks, tokens)

    def record_failure(
        self, *, source: str, title: str, kind: str, reason: str, url: str | None = None
    ) -> Outcome:
        """Note a document that could not be read at all."""
        with Session(self._engine) as session:
            document = self._find(session, source)
            if document is None:
                document = Document(
                    source=source, title=title, kind=kind, url=url, size_bytes=0, status="failed"
                )
                session.add(document)
            document.status, document.status_reason = "failed", reason[:500]
            session.commit()
        return Outcome(source, "failed", reason=reason[:500])

    def _find(self, session: Session, source: str) -> Document | None:
        return session.scalar(select(Document).where(Document.source == source))

    def _replace(
        self, session: Session, document: Document, loaded: LoadedDocument
    ) -> tuple[int, int]:
        s = self._settings
        spans = chunk_document(
            loaded,
            target_tokens=s.chunk_target_tokens,
            max_tokens=s.chunk_max_tokens,
            overlap_tokens=s.chunk_overlap_tokens,
        )
        if not spans:
            raise LoaderError("No text found in the document.")
        embedded = self._embedder.embed_documents([_embedding_input(loaded, sp) for sp in spans])

        session.execute(delete(Chunk).where(Chunk.document_id == document.id))
        session.add_all(
            Chunk(
                document_id=document.id,
                ordinal=ordinal,
                text=loaded.text[span.start : span.end],
                page=span.page,
                heading_path=span.heading_path,
                start_offset=span.start,
                end_offset=span.end,
                token_count=span.token_count,
                embedding=vector,
            )
            for ordinal, (span, vector) in enumerate(zip(spans, embedded.vectors, strict=True))
        )
        document.title = loaded.title
        document.kind = loaded.kind
        document.url = loaded.url
        document.attribution = loaded.attribution
        document.content = loaded.text
        document.content_hash = loaded.content_hash
        document.index_signature = self.index_signature
        document.embedding_model = self._embedder.model
        document.embedding_tokens = embedded.tokens
        document.size_bytes = loaded.size_bytes
        document.extent_count = loaded.extent_count
        document.status = "ready"
        document.synced_at = datetime.now(UTC)
        session.commit()
        return len(spans), embedded.tokens


def _embedding_input(loaded: LoadedDocument, span: ChunkSpan) -> str:
    """The title and heading go in with the passage, which often does not name its subject."""
    context = " > ".join(filter(None, [loaded.title, span.heading_path]))
    return f"{context}\n\n{loaded.text[span.start : span.end]}"
