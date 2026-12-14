"""The routes: ask a question, read a cited passage, and look at traces.

The operation ids match the method names of the front end's `ApiClient`.
"""

import logging
import uuid
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from pathlib import PurePosixPath
from typing import Annotated, Any, get_args

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.answer import AnswerPipeline, UnknownModel, build_pipeline
from app.claude import ClaudeError
from app.config import get_settings
from app.db import get_engine, get_session
from app.embeddings import EmbeddingError
from app.models import Chunk, Document, Trace
from app.schemas import (
    AskRequest,
    AskResult,
    Channel,
    Error,
    RetrievedChunk,
    SourcePassage,
    Stage,
    StageDetail,
    StageLatency,
    TraceDetail,
    TracePeriod,
    TraceRecord,
)

logger = logging.getLogger(__name__)
router = APIRouter()

_ASK_ERRORS = {
    status.HTTP_400_BAD_REQUEST: {"model": Error},
    status.HTTP_503_SERVICE_UNAVAILABLE: {"model": Error},
}
_NOT_FOUND = {status.HTTP_404_NOT_FOUND: {"model": Error}}
_PERIOD_DAYS = {"7d": 7, "30d": 30}


@lru_cache
def _pipeline() -> AnswerPipeline:
    return build_pipeline(get_engine(), get_settings())


def get_pipeline() -> AnswerPipeline:
    try:
        return _pipeline()
    except (EmbeddingError, ClaudeError) as error:  # a key is missing
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(error)) from error


@router.post("/ask", operation_id="ask", response_model=AskResult, responses=_ASK_ERRORS)
def ask(request: AskRequest, pipeline: Annotated[AnswerPipeline, Depends(get_pipeline)]) -> Any:
    """A cited answer, or "I don't know" with the closest passages."""
    try:
        return pipeline.ask(request.question, channel="web", model=request.model).result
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
    chunk_id: uuid.UUID, session: Annotated[Session, Depends(get_session)]
) -> SourcePassage:
    """One passage with the text around it, for reading a quote in context."""
    row = session.execute(
        select(Chunk, Document).join(Chunk.document).where(Chunk.id == chunk_id)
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
        # A local file is stored by its full path, of which only the name is anyone's business.
        source=document.url or PurePosixPath(document.source).name,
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


@router.get("/traces", operation_id="listTraces")
def list_traces(
    session: Annotated[Session, Depends(get_session)],
    period: TracePeriod | None = None,
    channel: Annotated[
        Channel | None, Query(description="Leave out for every channel but eval.")
    ] = None,
    limit: Annotated[int, Query(ge=1, le=1000)] = 200,
) -> list[TraceRecord]:
    """Questions asked, newest first. Times are UTC."""
    query = select(Trace).order_by(Trace.created_at.desc(), Trace.id).limit(limit)
    query = query.where(Trace.channel == channel if channel else Trace.channel != "eval")
    if period:
        now = datetime.now(UTC)
        since = (
            now.replace(hour=0, minute=0, second=0, microsecond=0)
            if period == "today"
            else now - timedelta(days=_PERIOD_DAYS[period])
        )
        query = query.where(Trace.created_at >= since)
    return [TraceRecord(**_record(trace)) for trace in session.scalars(query)]


@router.get("/traces/{trace_id}", operation_id="getTrace", responses=_NOT_FOUND)
def get_trace(
    trace_id: uuid.UUID, session: Annotated[Session, Depends(get_session)]
) -> TraceDetail:
    trace = session.get(Trace, trace_id)
    if trace is None:
        raise HTTPException(404, "No such trace.")
    return TraceDetail(
        **_record(trace),
        stages=[_stage(trace, stage) for stage in get_args(Stage)],
        retrieved=[
            RetrievedChunk(rank=rank, **entry)
            for rank, entry in enumerate(trace.retrieved_chunks, start=1)
        ],
    )


def _record(trace: Trace) -> dict[str, Any]:
    stages = get_args(Stage)
    return {
        "trace_id": trace.id,
        "asked_at": trace.created_at,
        "question": trace.question,
        "channel": trace.channel,
        "outcome": trace.outcome,
        "cost_usd": sum(getattr(trace, f"{stage}_cost_usd") for stage in stages),
        "latency_ms": StageLatency(
            **{stage: round(getattr(trace, f"{stage}_ms")) for stage in stages}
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
