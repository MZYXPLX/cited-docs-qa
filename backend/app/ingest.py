"""Store a loaded document: chunk it, embed it and replace what was there before."""

import logging
import threading
import uuid
from collections.abc import Callable, Iterator
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from sqlalchemy import Engine, delete, select
from sqlalchemy.orm import Session

from app import corpus
from app.chunking import CHUNKER_VERSION, ChunkSpan, chunk_document
from app.config import Settings
from app.crawl import PageFailure, PoliteClient, crawl_sitemap
from app.embeddings import Embedder
from app.loaders import SUPPORTED_EXTENSIONS, load_bytes
from app.loaders.base import LoadedDocument, LoaderError
from app.loaders.html import load_html
from app.models import Chunk, Document

logger = logging.getLogger(__name__)

Status = Literal["added", "updated", "unchanged", "failed"]

# The API indexes uploads and syncs on worker threads. One at a time, so that two reads of the
# same document cannot both write its passages.
_INDEXING = threading.Lock()
_LISTING = threading.Lock()


@dataclass(frozen=True)
class Outcome:
    source: str
    status: Status
    chunks: int = 0
    tokens: int = 0  # embedding tokens billed
    reason: str | None = None


class Ingestor:
    def __init__(
        self,
        engine: Engine,
        embedder: Embedder,
        settings: Settings,
        describe: Callable[[Exception], str] | None = None,
    ) -> None:
        """`describe` words the reason stored on a document whose indexing failed. Without it
        the error's own text is stored."""
        self._engine = engine
        self._embedder = embedder
        self._settings = settings
        self._describe = describe or (lambda error: str(error) or type(error).__name__)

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
        with _INDEXING, Session(self._engine) as session:
            document = self._find(session, loaded.source)
            if document is not None and self._is_current(document, loaded):
                document.synced_at = datetime.now(UTC)
                session.commit()
                return Outcome(loaded.source, "unchanged")

            # A document that has no passages yet has never been read, even if it was listed.
            is_new = document is None or document.content is None
            document = self._mark_processing(session, document, loaded)

            try:
                chunks, tokens = self._replace(session, document, loaded)
            except Exception as error:
                session.rollback()
                logger.debug("Could not index %s", loaded.source, exc_info=True)
                reason = self._describe(error)[:500]
                document.status, document.status_reason = "failed", reason
                session.commit()
                return Outcome(loaded.source, "failed", reason=reason)

            return Outcome(loaded.source, "added" if is_new else "updated", chunks, tokens)

    def begin(self, loaded: LoadedDocument) -> tuple[uuid.UUID, bool]:
        """List a document as being read, ahead of `ingest`, which may take a while.

        Returns its id, and False when the same text is already indexed and nothing is to do.
        """
        with _LISTING, Session(self._engine) as session:
            document = self._find(session, loaded.source)
            if document is not None and self._is_current(document, loaded):
                document.synced_at = datetime.now(UTC)
                session.commit()
                return document.id, False
            return self._mark_processing(session, document, loaded).id, True

    def _is_current(self, document: Document, loaded: LoadedDocument) -> bool:
        return (
            document.status == "ready"
            and document.content_hash == loaded.content_hash
            and document.index_signature == self.index_signature
        )

    def _mark_processing(
        self, session: Session, document: Document | None, loaded: LoadedDocument
    ) -> Document:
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
        return document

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


def ingest_sitemap(
    ingestor: Ingestor,
    client: PoliteClient,
    sitemap_url: str,
    *,
    max_pages: int,
    prefix: str | None = None,
) -> Iterator[Outcome]:
    """Index the help-centre pages a sitemap lists."""
    for page in crawl_sitemap(client, sitemap_url, max_pages=max_pages, prefix=prefix):
        if isinstance(page, PageFailure):
            yield ingestor.record_failure(
                source=page.url, title=page.url, kind="help-page", reason=page.reason, url=page.url
            )
            continue
        try:
            loaded = load_html(page.content, source=page.url, fallback_title=page.url)
        except LoaderError as error:
            yield ingestor.record_failure(
                source=page.url, title=page.url, kind="help-page", reason=str(error), url=page.url
            )
            continue
        yield ingestor.ingest(replace(loaded, kind="help-page", url=page.url))


def ingest_path(ingestor: Ingestor, target: Path) -> Iterator[Outcome]:
    """Index a file, a folder, or a corpus folder with a manifest."""
    if target.is_dir() and (target / corpus.MANIFEST).exists():
        for entry in corpus.read_manifest(target):
            yield _file(
                ingestor,
                target / entry.file,
                source=entry.url,
                title=entry.title,
                kind=entry.kind,
                url=entry.url,
                attribution=entry.attribution,
            )
    elif target.is_dir():
        for path in sorted(target.rglob("*")):
            hidden = any(part.startswith(".") for part in path.relative_to(target).parts)
            if path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS and not hidden:
                yield _file(ingestor, path)
    elif target.is_file():
        yield _file(ingestor, target)
    else:
        raise LoaderError(f"No such file or folder: {target}")


def _file(ingestor: Ingestor, path: Path, *, source: str | None = None, **known: str) -> Outcome:
    """`known` is what a manifest says about the file; it wins over what the file says."""
    source = source or path.resolve().as_posix()
    try:
        loaded = load_bytes(path.read_bytes(), name=path.name, source=source)
    except (LoaderError, OSError) as error:
        missing = isinstance(error, FileNotFoundError)
        return ingestor.record_failure(
            source=source,
            title=known.get("title", path.name),
            kind=known.get("kind", _kind_of(path)),
            reason="The file is missing. Run: uv run cited fetch" if missing else str(error),
            url=known.get("url"),
        )
    return ingestor.ingest(replace(loaded, **known))


def _kind_of(path: Path) -> str:
    return {".pdf": "pdf", ".html": "html", ".htm": "html"}.get(path.suffix.lower(), "markdown")


def _embedding_input(loaded: LoadedDocument, span: ChunkSpan) -> str:
    """The title and heading go in with the passage, which often does not name its subject."""
    context = " > ".join(filter(None, [loaded.title, span.heading_path]))
    return f"{context}\n\n{loaded.text[span.start : span.end]}"
