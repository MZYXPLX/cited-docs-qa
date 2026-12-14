"""What the API sends and receives.

Names and fields follow `frontend/lib/api/types.ts`, so that the types generated from the OpenAPI
schema can take that file's place. Fields are camelCase on the wire. None has a default, so
that the generated types have no optional ones.
"""

import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from pydantic.alias_generators import to_camel

Stage = Literal["embed", "retrieve", "generate", "check"]
Channel = Literal["web", "slack", "cli", "eval"]
# "error": the question was asked but no reply could be made. Only traces have it.
TraceOutcome = Literal["answered", "unknown", "error"]
TracePeriod = Literal["today", "7d", "30d"]
DocumentKind = Literal["pdf", "help-page", "markdown", "html"]


class ApiModel(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel, validate_by_name=True, validate_by_alias=True
    )


QuestionText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)
]


class AskRequest(ApiModel):
    question: QuestionText
    model: str | None = Field(
        default=None,
        description="One of the offered answer models. Leave out for the default model.",
    )


class Question(ApiModel):
    text: str


class Passage(ApiModel):
    """An exact piece of text from one chunk of one document."""

    chunk_id: uuid.UUID
    document_id: uuid.UUID
    document_title: str
    page: int | None = Field(description="PDF page number, or null for sources without pages.")
    heading: str | None = Field(description="Section heading, or null when the source has none.")
    quote: str
    start_offset: int = Field(
        description="Where `quote` starts in the chunk text, in UTF-16 code units, as "
        "JavaScript string indices count."
    )
    end_offset: int = Field(description="Where `quote` ends, counted the same way.")


class Citation(Passage):
    marker: int = Field(description="The number shown in the answer.")


class Sentence(ApiModel):
    text: str
    markers: list[int] = Field(description="Markers of the citations that back this sentence.")


class StageLatency(ApiModel):
    """Milliseconds spent in each step."""

    embed: int
    retrieve: int
    generate: int
    check: int


class TraceSummary(ApiModel):
    cost_usd: float
    latency_ms: StageLatency


class Answer(ApiModel):
    status: Literal["answered"]
    question: Question
    sentences: list[Sentence]
    citations: list[Citation]
    trace: TraceSummary


class Refusal(ApiModel):
    """The "I don't know" result."""

    status: Literal["unknown"]
    question: Question
    reason: str = Field(description="Why the closest passages were not enough.")
    closest: list[Passage]
    trace: TraceSummary


AskResult = Annotated[Answer | Refusal, Field(discriminator="status")]


class SourcePassage(ApiModel):
    """A chunk with the text around it, for reading a quote in context."""

    chunk_id: uuid.UUID
    document_id: uuid.UUID
    document_title: str
    document_kind: DocumentKind
    source: str = Field(
        description="File name for an uploaded file, address for a help-centre or web page."
    )
    page: int | None
    heading: str | None
    before: str
    text: str
    after: str


class RetrievedChunk(ApiModel):
    rank: int = Field(description="1 is the closest match.")
    chunk_id: uuid.UUID
    document_title: str
    page: int | None
    heading: str | None
    cited: bool = Field(description="The answer quotes this chunk.")


class TraceRecord(TraceSummary):
    trace_id: uuid.UUID
    asked_at: datetime
    question: str
    channel: Channel
    outcome: TraceOutcome


class StageDetail(ApiModel):
    stage: Stage
    model: str | None = Field(description="Null for the steps that call no model.")
    tokens_in: int | None
    tokens_out: int | None
    cost_usd: float


class TraceDetail(TraceRecord):
    stages: list[StageDetail]
    retrieved: list[RetrievedChunk]


class Error(ApiModel):
    detail: str
