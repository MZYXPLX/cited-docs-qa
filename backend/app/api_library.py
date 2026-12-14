"""The routes behind the Ask and Documents screens: what is in the library, uploading to it and
syncing the help centre.

The operation ids match the method names of the front end's `ApiClient`.
"""

import logging
import uuid
from functools import lru_cache
from pathlib import PurePosixPath
from typing import Annotated, Any

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    HTTPException,
    Query,
    UploadFile,
    status,
)
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import corpus, evaluation
from app.config import Settings, get_settings
from app.crawl import PoliteClient
from app.db import get_engine, get_session
from app.embeddings import EmbeddingError, get_embedder
from app.ingest import Ingestor
from app.loaders import SUPPORTED_EXTENSIONS, load_bytes
from app.loaders.base import LoaderError
from app.models import Chunk, Document
from app.schemas import (
    ApiError,
    AskOverview,
    DocumentChunk,
    DocumentSummary,
    ExampleQuestion,
    Extent,
    FailedStatus,
    HelpCentreSource,
    LibraryDocument,
    ProcessingStatus,
    ReadyStatus,
    SyncStatus,
    UploadResult,
)
from app.sync import Syncer, help_centre

logger = logging.getLogger(__name__)
router = APIRouter()

_EXAMPLES = 3  # answerable questions offered from the eval set, plus one that is not
_MAX_NAME = 200
_NOT_FOUND = {status.HTTP_404_NOT_FOUND: {"model": ApiError}}


def shown_source(document: Document) -> str:
    """A local or uploaded file is stored by its path, of which only the name is anyone's
    business."""
    return document.url or PurePosixPath(document.source).name


def _summary(document: Document) -> dict[str, Any]:
    return {
        "document_id": document.id,
        "title": document.title,
        "kind": document.kind,
        "source": shown_source(document),
    }


@router.get("/overview/ask", operation_id="getAskOverview")
def get_ask_overview(
    session: Annotated[Session, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> AskOverview:
    ready = session.scalars(
        select(Document).where(Document.status == "ready").order_by(Document.title)
    ).all()
    return AskOverview(
        organisation=settings.organisation,
        documents=[DocumentSummary(**_summary(document)) for document in ready],
        example_questions=_examples(settings, {document.source for document in ready}),
    )


def _examples(settings: Settings, sources: set[str]) -> list[ExampleQuestion]:
    """The configured questions, or some from the eval set that the library can answer."""
    if settings.example_questions:
        return [
            ExampleQuestion(id=f"example-{number}", text=text)
            for number, text in enumerate(settings.example_questions, start=1)
        ]
    try:
        items = evaluation.load_questions(evaluation.QUESTIONS, "smoke")
        manifest = corpus.read_manifest(corpus.DEFAULT_DIRECTORY)
    except (OSError, ValueError, evaluation.EvalError):  # not there in a container image
        return []
    urls = {entry.file: entry.url for entry in manifest}

    # One per document, so that the questions are not all about the same thing.
    answerable = {
        item.document: item
        for item in reversed(items)
        if item.type == "answerable" and urls.get(item.document) in sources
    }
    if not answerable:
        return []
    picked = list(reversed(answerable.values()))[:_EXAMPLES]
    picked += [item for item in items if item.type == "unanswerable"][:1]
    return [ExampleQuestion(id=item.id, text=item.question) for item in picked]


@router.get("/documents", operation_id="listDocuments")
def list_documents(session: Annotated[Session, Depends(get_session)]) -> list[LibraryDocument]:
    """Every document, newest first, including those still being read and those that failed."""
    passages = dict(
        session.execute(select(Chunk.document_id, func.count()).group_by(Chunk.document_id)).all()
    )
    documents = session.scalars(select(Document).order_by(Document.created_at.desc(), Document.id))
    return [_library_document(document, passages.get(document.id, 0)) for document in documents]


def _library_document(document: Document, passages: int) -> LibraryDocument:
    if document.status == "failed":
        reason = document.status_reason or "It could not be read."
        state = FailedStatus(state="failed", reason=reason)
    elif document.status == "processing":
        state = ProcessingStatus(state="processing")
    else:
        state = ReadyStatus(state="ready")
    extent = None
    if document.extent_count is not None:
        unit = "page" if document.kind == "pdf" else "section"
        extent = Extent(unit=unit, count=document.extent_count)
    return LibraryDocument(
        **_summary(document),
        extent=extent,
        chunk_count=passages if passages or document.status == "ready" else None,
        size_bytes=document.size_bytes,
        added_at=document.created_at,
        last_synced_at=document.synced_at,
        status=state,
    )


@router.get("/documents/{document_id}/chunks", operation_id="getFirstChunks", responses=_NOT_FOUND)
def get_first_chunks(
    document_id: uuid.UUID,
    session: Annotated[Session, Depends(get_session)],
    limit: Annotated[int, Query(ge=1, le=20)] = 3,
) -> list[DocumentChunk]:
    """The opening passages of one document, in reading order."""
    if session.get(Document, document_id) is None:
        raise HTTPException(404, "No such document.")
    chunks = session.scalars(
        select(Chunk).where(Chunk.document_id == document_id).order_by(Chunk.ordinal).limit(limit)
    )
    return [
        DocumentChunk(
            chunk_id=chunk.id, page=chunk.page, heading=chunk.heading_path, text=chunk.text
        )
        for chunk in chunks
    ]


# Uploading


def _describe_failure(error: Exception) -> str:
    """What the library shows. A provider's or the database's own words stay in the log."""
    if isinstance(error, LoaderError):
        return str(error)
    logger.error("Could not index a document", exc_info=error)
    if isinstance(error, EmbeddingError):
        return "Search indexing is unavailable at the moment. Add the document again later."
    return "The document could not be indexed."


@lru_cache
def _ingestor() -> Ingestor:
    settings = get_settings()
    return Ingestor(get_engine(), get_embedder(settings), settings, describe=_describe_failure)


def get_ingestor() -> Ingestor:
    try:
        return _ingestor()
    except EmbeddingError as error:  # the key is missing
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(error)) from error


def _file_name(raw: str | None) -> str:
    name = PurePosixPath((raw or "").replace("\\", "/")).name
    return "".join(char for char in name if char.isprintable()).strip()[-_MAX_NAME:]


@router.post(
    "/documents",
    operation_id="uploadDocuments",
    status_code=status.HTTP_202_ACCEPTED,
    responses={code: {"model": ApiError} for code in (400, 413, 422, 503)},
)
def upload_document(
    file: UploadFile,
    background: BackgroundTasks,
    ingestor: Annotated[Ingestor, Depends(get_ingestor)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> UploadResult:
    """Add one PDF, Markdown or HTML file. It is read at once and indexed after the reply; the
    document list says when it is ready. A file with the same name replaces the earlier one."""
    name = _file_name(file.filename)
    if PurePosixPath(name).suffix.lower() not in SUPPORTED_EXTENSIONS:
        raise HTTPException(400, "Only PDF, Markdown and HTML files can be added.")
    data = file.file.read(settings.upload_max_bytes + 1)
    if not data:
        raise HTTPException(400, "The file is empty.")
    if len(data) > settings.upload_max_bytes:
        limit = settings.upload_max_bytes / 1_000_000
        raise HTTPException(413, f"The file is larger than {limit:g} MB.")
    try:
        loaded = load_bytes(data, name=name, source=f"upload/{name}")
    except LoaderError as error:
        raise HTTPException(422, str(error)) from error
    except Exception as error:  # a file can be broken in more ways than a loader expects
        logger.warning("Could not read %s", name, exc_info=True)
        raise HTTPException(422, "The file could not be read.") from error

    document_id, needed = ingestor.begin(loaded)
    if needed:
        background.add_task(ingestor.ingest, loaded)
    return UploadResult(document_id=document_id, status="processing" if needed else "ready")


# The help centre


@lru_cache
def get_syncer() -> Syncer:
    return Syncer()


def get_crawler(settings: Annotated[Settings, Depends(get_settings)]) -> PoliteClient:
    return PoliteClient(settings)


@router.get("/source", operation_id="getSource")
def get_source(
    session: Annotated[Session, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> HelpCentreSource:
    return help_centre(session, settings)


def _sync_status(syncer: Syncer, session: Session, settings: Settings) -> SyncStatus:
    job = syncer.job
    return SyncStatus(
        state=job.state,
        new_pages=job.new_pages,
        failed_pages=job.failed_pages,
        reason=job.reason,
        source=help_centre(session, settings),
    )


@router.get("/source/sync", operation_id="getSyncStatus")
def get_sync_status(
    syncer: Annotated[Syncer, Depends(get_syncer)],
    session: Annotated[Session, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> SyncStatus:
    return _sync_status(syncer, session, settings)


@router.post(
    "/source/sync",
    operation_id="syncSource",
    status_code=status.HTTP_202_ACCEPTED,
    responses={code: {"model": ApiError} for code in (400, 503)},
)
def sync_source(
    background: BackgroundTasks,
    syncer: Annotated[Syncer, Depends(get_syncer)],
    ingestor: Annotated[Ingestor, Depends(get_ingestor)],
    crawler: Annotated[PoliteClient, Depends(get_crawler)],
    session: Annotated[Session, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> SyncStatus:
    """Start reading the help centre, unless that is already under way. `getSyncStatus` says
    how it goes."""
    if not settings.help_centre_sitemap_url:
        raise HTTPException(400, "No help centre is set up. Set HELP_CENTRE_SITEMAP_URL.")
    if syncer.start():
        background.add_task(syncer.run, ingestor, crawler, settings)
    return _sync_status(syncer, session, settings)
