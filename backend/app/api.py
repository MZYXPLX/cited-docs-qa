"""The routes: ask a question, read a cited passage, and look at traces.

The operation ids match the method names of the front end's `ApiClient`.
"""

import logging
import uuid
from datetime import UTC, datetime
from functools import lru_cache
from typing import Annotated, Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import ColumnElement, select, true
from sqlalchemy.orm import Session

from app import answer_settings
from app.access import Reader, get_reader, visible_to
from app.answer import AnswerPipeline, UnknownModel, build_pipeline
from app.api_library import shown_source
from app.claude import ClaudeError
from app.config import get_settings
from app.db import get_engine, get_session
from app.embeddings import EmbeddingError
from app.models import Chunk, Document, Trace
from app.schemas import (
    STAGES,
    ApiError,
    AskRequest,
    AskResult,
    Channel,
    RetrievedChunk,
    SourcePassage,
    Stage,
    StageDetail,
    StageLatency,
    TraceDetail,
    TracePeriod,
    TraceRecord,
    TraceStats,
)
from app.stats import Asked, since, summarise

logger = logging.getLogger(__name__)
router = APIRouter()

_ASK_ERRORS = {
    status.HTTP_400_BAD_REQUEST: {"model": ApiError},
    status.HTTP_503_SERVICE_UNAVAILABLE: {"model": ApiError},
}
_NOT_FOUND = {status.HTTP_404_NOT_FOUND: {"model": ApiError}}


@lru_cache
def _pipeline() -> AnswerPipeline:
    return build_pipeline(get_engine(), get_settings())


def get_pipeline() -> AnswerPipeline:
    try:
        return _pipeline()
    except (EmbeddingError, ClaudeError) as error:  # a key is missing
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(error)) from error


@router.post("/ask", operation_id="ask", response_model=AskResult, responses=_ASK_ERRORS)
def ask(
    request: AskRequest,
    pipeline: Annotated[AnswerPipeline, Depends(get_pipeline)],
    reader: Annotated[Reader, Depends(get_reader)],
) -> Any:
    """A cited answer, or "I don't know" with the closest passages, from the documents the
    person may read."""
    with Session(pipeline.engine) as session:
        tuning = answer_settings.current(session, pipeline.settings, pipeline.embedder.model)
    try:
        return pipeline.ask(
            request.question, channel="web", reader=reader, model=request.model, tuning=tuning
        ).result
    except UnknownModel as error:
        raise HTTPException(400, str(error)) from error
    except EmbeddingError as error:
        logger.error("Search failed: %s", error)
        raise HTTPException(503, "Search is unavailable at the moment.") from error
    except ClaudeError as error:
        raise HTTPException(503, str(error)) from error


@router.get(
    "/passages/{chunk_id}",
    operation_id="getSourcePassage",
    response_model=SourcePassage,
    responses=_NOT_FOUND,
)
def get_source_passage(
    chunk_id: uuid.UUID,
    session: Annotated[Session, Depends(get_session)],
    reader: Annotated[Reader, Depends(get_reader)],
) -> SourcePassage:
    """One passage with the text around it, for reading a quote in context. A passage the
    person may not read is not found, as if it did not exist."""
    row = session.execute(
        select(Chunk, Document)
        .join(Chunk.document)
        .where(Chunk.id == chunk_id, visible_to(reader, Document.id))
    ).first()
    if row is None:
        raise HTTPException(404, "No such passage. Its document may have changed since.")
    chunk, document = row
    before, after = surrounding(
        document.content or "",
        chunk.start_offset,
        chunk.end_offset,
        get_settings().source_context_chars,
    )
    return SourcePassage(
        chunk_id=chunk.id,
        document_id=document.id,
        document_title=document.title,
        document_kind=document.kind,
        source=shown_source(document),
        page=chunk.page,
        heading=chunk.heading_path,
        before=before,
        text=chunk.text,
        after=after,
    )


def surrounding(content: str, start: int, end: int, chars: int) -> tuple[str, str]:
    """Up to `chars` characters either side of a passage, not starting or ending mid-word."""
    first, last = max(0, start - chars), min(len(content), end + chars)
    before, after = content[first:start], content[end:last]
    if first > 0 and not content[first - 1].isspace():
        words = before.split(maxsplit=1)
        before = words[1] if len(words) == 2 else ""
    if last < len(content) and not content[last].isspace():
        words = after.rsplit(maxsplit=1)
        after = words[0] if len(words) == 2 else ""
    return before.strip(), after.strip()


def get_zone(
    tz: Annotated[
        str, Query(description="IANA time zone that days and hours are counted in.")
    ] = "UTC",
) -> ZoneInfo:
    try:
        return ZoneInfo(tz)
    except (ZoneInfoNotFoundError, ValueError, OSError) as error:
        raise HTTPException(400, "Unknown time zone.") from error


def _readable(reader: Reader) -> ColumnElement[bool]:
    """The traces a person may look at: their own, or every one for the administrator."""
    return true() if reader.is_admin else Trace.person_id == reader.person_id


@router.get("/traces", operation_id="listTraces")
def list_traces(
    session: Annotated[Session, Depends(get_session)],
    zone: Annotated[ZoneInfo, Depends(get_zone)],
    reader: Annotated[Reader, Depends(get_reader)],
    period: TracePeriod | None = None,
    channel: Annotated[
        Channel | None, Query(description="Leave out for every channel but eval.")
    ] = None,
    limit: Annotated[int, Query(ge=1, le=1000)] = 200,
) -> list[TraceRecord]:
    """Questions asked, newest first: the person's own, or everyone's for the administrator.
    Times are UTC."""
    query = select(Trace).order_by(Trace.created_at.desc(), Trace.id).limit(limit)
    query = query.where(_readable(reader))
    query = query.where(Trace.channel == channel if channel else Trace.channel != "eval")
    if period:
        query = query.where(Trace.created_at >= since(period, zone, datetime.now(UTC)))
    return [TraceRecord(**_record(trace)) for trace in session.scalars(query)]


# Before the route for one trace, which would otherwise take "summary" for an id.
@router.get("/traces/summary", operation_id="getTraceSummary")
def get_trace_summary(
    session: Annotated[Session, Depends(get_session)],
    zone: Annotated[ZoneInfo, Depends(get_zone)],
    reader: Annotated[Reader, Depends(get_reader)],
    period: TracePeriod,
) -> TraceStats:
    """Totals and latency over a period, for every channel but eval, over the traces the
    person may look at."""
    now = datetime.now(UTC)
    traces = session.scalars(
        select(Trace).where(
            _readable(reader),
            Trace.channel != "eval",
            Trace.created_at >= since(period, zone, now),
        )
    )
    asked = []
    for trace in traces:
        record = _record(trace)
        asked.append(
            Asked(
                at=trace.created_at,
                ms=sum(record["latency_ms"].model_dump().values()),
                cost_usd=record["cost_usd"],
                replied=trace.outcome != "error",
            )
        )
    return summarise(asked, period, zone, now)


@router.get("/traces/{trace_id}", operation_id="getTrace", responses=_NOT_FOUND)
def get_trace(
    trace_id: uuid.UUID,
    session: Annotated[Session, Depends(get_session)],
    reader: Annotated[Reader, Depends(get_reader)],
) -> TraceDetail:
    """One trace. Another person's is not found, unless the administrator asks."""
    trace = session.scalar(select(Trace).where(Trace.id == trace_id, _readable(reader)))
    if trace is None:
        raise HTTPException(404, "No such trace.")
    return TraceDetail(
        **_record(trace),
        stages=[_stage(trace, stage) for stage in STAGES],
        retrieved=_retrieved(session, reader, trace),
    )


def _retrieved(session: Session, reader: Reader, trace: Trace) -> list[RetrievedChunk]:
    """The passages the trace kept, without those from documents the person can no longer
    read: groups may have changed since. The administrator sees every one."""
    entries = list(enumerate(trace.retrieved_chunks, start=1))
    if not reader.is_admin:
        mentioned = {entry.get("document_id") for _, entry in entries}
        readable = {
            str(document_id)
            for document_id in session.scalars(
                select(Document.id).where(
                    Document.id.in_([uuid.UUID(d) for d in mentioned if d]),
                    visible_to(reader, Document.id),
                )
            )
        }
        entries = [(rank, e) for rank, e in entries if e.get("document_id") in readable]
    return [
        RetrievedChunk(
            rank=rank,
            chunk_id=entry["chunk_id"],
            document_title=entry["document_title"],
            page=entry["page"],
            heading=entry["heading"],
            cited=entry["cited"],
        )
        for rank, entry in entries
    ]


def _record(trace: Trace) -> dict[str, Any]:
    return {
        "trace_id": trace.id,
        "asked_at": trace.created_at,
        "question": trace.question,
        "channel": trace.channel,
        "outcome": trace.outcome,
        "cost_usd": sum(getattr(trace, f"{stage}_cost_usd") for stage in STAGES),
        "latency_ms": StageLatency(
            **{stage: round(getattr(trace, f"{stage}_ms")) for stage in STAGES}
        ),
    }


def _stage(trace: Trace, stage: Stage) -> StageDetail:
    model = tokens_in = tokens_out = None
    if stage == "embed":
        model, tokens_in = trace.embedding_model, trace.embed_tokens
    elif stage == "generate" and trace.model:
        model, tokens_out = trace.model, trace.output_tokens
        tokens_in = trace.input_tokens + trace.cache_write_tokens + trace.cache_read_tokens
    return StageDetail(
        stage=stage,
        model=model,
        tokens_in=tokens_in,
        tokens_out=tokens_out,
        cost_usd=getattr(trace, f"{stage}_cost_usd"),
    )
