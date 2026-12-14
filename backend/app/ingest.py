"""Store a loaded document: chunk it, embed it and replace what was there before.

A folder or a sitemap read again also removes the documents it no longer lists. A new document
joins "Everyone" unless it is given groups (D16).
"""

import logging
import threading
import uuid
from collections.abc import Callable, Collection, Iterator, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from sqlalchemy import Engine, delete, select
from sqlalchemy.orm import Session

from app import corpus
from app.access import EVERYONE, set_document_groups
from app.chunking import CHUNKER_VERSION, ChunkSpan, chunk_document
from app.config import Settings
from app.crawl import PageFailure, PoliteClient, fetch_pages, list_sitemap
from app.embeddings import Embedder
from app.loaders import SUPPORTED_EXTENSIONS, load_bytes
from app.loaders.base import LoadedDocument, LoaderError
from app.loaders.html import load_html
from app.models import Chunk, Document

logger = logging.getLogger(__name__)

Status = Literal["added", "updated", "unchanged", "failed", "removed"]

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

    def ingest(
        self,
        loaded: LoadedDocument,
        *,
        groups: Sequence[str] | None = None,
        origin: str | None = None,
    ) -> Outcome:
        """Index one document, unless the same text is already indexed the same way.

        `groups`, when given, become the document's groups; otherwise a new document joins
        "Everyone" and one already here keeps its own. `origin` is the folder or sitemap that
        lists it; when not given, the one recorded stays.

        A failure is recorded on the document and does not raise. Passages from the last good
        read stay searchable until a new read succeeds.
        """
        with _INDEXING, Session(self._engine) as session:
            document = self._find(session, loaded.source)
            if document is not None and self._is_current(document, loaded):
                _place(session, document, groups, origin)
                document.synced_at = datetime.now(UTC)
                session.commit()
                return Outcome(loaded.source, "unchanged")

            # A document that has no passages yet has never been read, even if it was listed.
            is_new = document is None or document.content is None
            document = self._mark_processing(session, document, loaded, groups, origin)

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

    def begin(
        self, loaded: LoadedDocument, *, groups: Sequence[str] | None = None
    ) -> tuple[uuid.UUID, bool]:
        """List a document as being read, ahead of `ingest`, which may take a while.

        Returns its id, and False when the same text is already indexed and nothing is to do.
        """
        with _LISTING, Session(self._engine) as session:
            document = self._find(session, loaded.source)
            if document is not None and self._is_current(document, loaded):
                _place(session, document, groups, None)
                document.synced_at = datetime.now(UTC)
                session.commit()
                return document.id, False
            return self._mark_processing(session, document, loaded, groups, None).id, True

    def _is_current(self, document: Document, loaded: LoadedDocument) -> bool:
        return (
            document.status == "ready"
            and document.content_hash == loaded.content_hash
            and document.index_signature == self.index_signature
        )

    def _mark_processing(
        self,
        session: Session,
        document: Document | None,
        loaded: LoadedDocument,
        groups: Sequence[str] | None,
        origin: str | None,
    ) -> Document:
        if document is None:
            document = _new(
                session,
                groups,
                source=loaded.source,
                title=loaded.title,
                kind=loaded.kind,
                size_bytes=loaded.size_bytes,
            )
        _place(session, document, groups, origin)
        document.status = "processing"
        document.status_reason = None
        session.commit()
        return document

    def record_failure(
        self,
        *,
        source: str,
        title: str,
        kind: str,
        reason: str,
        url: str | None = None,
        groups: Sequence[str] | None = None,
        origin: str | None = None,
    ) -> Outcome:
        """Note a document that could not be read at all."""
        with Session(self._engine) as session:
            document = self._find(session, source)
            if document is None:
                document = _new(
                    session, groups, source=source, title=title, kind=kind, url=url, size_bytes=0
                )
            _place(session, document, groups, origin)
            document.status, document.status_reason = "failed", reason[:500]
            session.commit()
        return Outcome(source, "failed", reason=reason[:500])

    def remove_missing(self, origin: str, listed: Collection[str]) -> list[Outcome]:
        """Remove the documents `origin` listed before but lists no longer, with their
        passages. Citations of them then find nothing."""
        with _INDEXING, Session(self._engine) as session:
            removed = session.scalars(
                delete(Document)
                .where(Document.origin == origin, Document.source.not_in(listed))
                .returning(Document.source)
            ).all()
            session.commit()
        return [Outcome(source, "removed") for source in sorted(removed)]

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

        now = datetime.now(UTC)
        if document.content_hash != loaded.content_hash:
            document.updated_at = now  # not when only the way it is indexed changed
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
        document.synced_at = now
        session.commit()
        return len(spans), embedded.tokens


def _new(session: Session, groups: Sequence[str] | None, **columns: object) -> Document:
    """A document listed for the first time. Without groups of its own it joins "Everyone"."""
    document = Document(status="processing", **columns)
    session.add(document)
    session.flush()  # for its id
    if groups is None:
        set_document_groups(session, document.id, [EVERYONE])
    return document


def _place(
    session: Session, document: Document, groups: Sequence[str] | None, origin: str | None
) -> None:
    if origin is not None:
        document.origin = origin
    if groups is not None:
        set_document_groups(session, document.id, groups)


def sitemap_origin(sitemap_url: str, prefix: str | None) -> str:
    """The same sitemap synced for two prefixes is two origins, so neither removes the
    other's pages."""
    return f"{sitemap_url} {prefix}" if prefix else sitemap_url


def ingest_sitemap(
    ingestor: Ingestor,
    client: PoliteClient,
    sitemap_url: str,
    *,
    max_pages: int,
    prefix: str | None = None,
    groups: Sequence[str] | None = None,
) -> Iterator[Outcome]:
    """Index the help-centre pages a sitemap lists, the first `max_pages` of them, and remove
    the pages it listed before but lists no longer."""
    origin = sitemap_origin(sitemap_url, prefix)
    listing = list_sitemap(client, sitemap_url, prefix=prefix)
    kept = set(listing.pages)
    for page in fetch_pages(client, listing.pages[:max_pages]):
        kept.add(page.url)  # after redirects, which is what a page is stored under
        failed = {"source": page.url, "title": page.url, "kind": "help-page", "url": page.url}
        if isinstance(page, PageFailure):
            yield ingestor.record_failure(
                **failed, reason=page.reason, groups=groups, origin=origin
            )
            continue
        try:
            loaded = load_html(page.content, source=page.url, fallback_title=page.url)
        except LoaderError as error:
            yield ingestor.record_failure(**failed, reason=str(error), groups=groups, origin=origin)
            continue
        loaded = replace(loaded, kind="help-page", url=page.url)
        yield ingestor.ingest(loaded, groups=groups, origin=origin)
    # A sitemap that could not be read in full proves nothing about what is gone.
    if listing.complete:
        yield from ingestor.remove_missing(origin, kept)


def ingest_path(
    ingestor: Ingestor,
    target: Path,
    *,
    groups: Sequence[str] | None = None,
    groups_by_address: Mapping[str, Sequence[str]] | None = None,
) -> Iterator[Outcome]:
    """Index a file, a folder, or a corpus folder with a manifest. A folder read again also
    removes the documents it held before but holds no longer. `groups_by_address` gives some of
    a manifest's documents groups of their own."""
    own_groups = groups_by_address or {}
    origin = target.resolve().as_posix()
    if target.is_dir() and (target / corpus.MANIFEST).exists():
        listed = []
        for entry in corpus.read_manifest(target):
            listed.append(entry.url)
            yield _file(
                ingestor,
                target / entry.file,
                (own_groups.get(entry.url, groups), origin),
                source=entry.url,
                title=entry.title,
                kind=entry.kind,
                url=entry.url,
                attribution=entry.attribution,
            )
        yield from ingestor.remove_missing(origin, listed)
    elif target.is_dir():
        listed = []
        for path in sorted(target.rglob("*")):
            hidden = any(part.startswith(".") for part in path.relative_to(target).parts)
            if path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS and not hidden:
                outcome = _file(ingestor, path, (groups, origin))
                listed.append(outcome.source)
                yield outcome
        yield from ingestor.remove_missing(origin, listed)
    elif target.is_file():
        yield _file(ingestor, target, (groups, None))
    else:
        raise LoaderError(f"No such file or folder: {target}")


def _file(
    ingestor: Ingestor,
    path: Path,
    placed: tuple[Sequence[str] | None, str | None],
    *,
    source: str | None = None,
    **known: str,
) -> Outcome:
    """`placed` is the groups and the origin to give the document. `known` is what a manifest
    says about the file; it wins over what the file says."""
    groups, origin = placed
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
            groups=groups,
            origin=origin,
        )
    return ingestor.ingest(replace(loaded, **known), groups=groups, origin=origin)


def _kind_of(path: Path) -> str:
    return {".pdf": "pdf", ".html": "html", ".htm": "html"}.get(path.suffix.lower(), "markdown")


def _embedding_input(loaded: LoadedDocument, span: ChunkSpan) -> str:
    """The title and heading go in with the passage, which often does not name its subject."""
    context = " > ".join(filter(None, [loaded.title, span.heading_path]))
    return f"{context}\n\n{loaded.text[span.start : span.end]}"
