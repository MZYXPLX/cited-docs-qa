"""What the API sends and receives.

The front end's types are generated from the OpenAPI schema these make (`npm run gen:api`), so
a change here is a change to the screens' types. Fields are camelCase on the wire. None of the
replies' fields has a default, so that the generated types have no optional ones.

A choice between a few values is a named alias (`type X = ...`), which gives it a name of its
own in the schema and so in TypeScript.
"""

import uuid
from datetime import datetime
from typing import Annotated, Literal, get_args

from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from pydantic.alias_generators import to_camel

type Stage = Literal["embed", "retrieve", "generate", "check"]
STAGES: tuple[str, ...] = get_args(Stage.__value__)  # in the order they run
type Channel = Literal["web", "slack", "cli", "eval"]
# "error": the question was asked but no reply could be made. Only traces have it.
type TraceOutcome = Literal["answered", "unknown", "error"]
type TracePeriod = Literal["today", "7d", "30d"]
type DocumentKind = Literal["pdf", "help-page", "markdown", "html"]
type QuestionType = Literal["answerable", "unanswerable"]
type Verdict = Literal["correct", "partial", "wrong"]


class ApiModel(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel, validate_by_name=True, validate_by_alias=True
    )


class ApiError(ApiModel):
    detail: str


class About(ApiModel):
    """What kind of copy of the app this is."""

    demo_mode: bool
    writes_enabled: bool = Field(
        description="False when documents, access and settings cannot be changed."
    )
    repository_url: str | None


# Asking


QuestionText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)
]


class AskRequest(ApiModel):
    question: QuestionText
    model: str | None = Field(
        default=None,
        description="One of the offered answer models. Leave out for the one in the settings.",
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


type AskResult = Annotated[Answer | Refusal, Field(discriminator="status")]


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


# Documents


class DocumentSummary(ApiModel):
    document_id: uuid.UUID
    title: str
    kind: DocumentKind
    source: str = Field(
        description="File name for an uploaded file, address for a help-centre or web page."
    )


class ExampleQuestion(ApiModel):
    id: str
    text: str


class AskOverview(ApiModel):
    organisation: str
    documents: list[DocumentSummary] = Field(description="Those that can be quoted from.")
    example_questions: list[ExampleQuestion]


class ReadyStatus(ApiModel):
    state: Literal["ready"]


class ProcessingStatus(ApiModel):
    state: Literal["processing"]


class FailedStatus(ApiModel):
    state: Literal["failed"]
    reason: str


type DocumentStatus = Annotated[
    ReadyStatus | ProcessingStatus | FailedStatus, Field(discriminator="state")
]


class Extent(ApiModel):
    unit: Literal["page", "section"]
    count: int


class LibraryDocument(DocumentSummary):
    extent: Extent | None = Field(description="Null until the document has been read.")
    chunk_count: int | None
    size_bytes: int
    added_at: datetime
    last_synced_at: datetime | None = Field(description="When it was last read, changed or not.")
    updated_at: datetime | None = Field(
        description="When its text last changed. Null until it has been read."
    )
    status: DocumentStatus


class DocumentChunk(ApiModel):
    chunk_id: uuid.UUID
    page: int | None
    heading: str | None
    text: str


class UploadResult(ApiModel):
    document_id: uuid.UUID
    status: Literal["ready", "processing"] = Field(
        description="`ready` when the same text was already in the library."
    )


class HelpCentreSource(ApiModel):
    sitemap_url: str | None = Field(description="Null when no help centre is set up.")
    pages_found: int
    last_synced_at: datetime | None
    sync_every_minutes: int | None = Field(description="Null when it is synced only by hand.")


class SyncStatus(ApiModel):
    """The latest sync of the help centre, since the API started."""

    state: Literal["idle", "running", "done", "failed"]
    new_pages: int
    failed_pages: int
    removed_pages: int = Field(description="Pages the sitemap no longer lists, now removed.")
    reason: str | None = Field(description="Why the sync failed.")
    source: HelpCentreSource


# Traces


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


class LatencyBucket(ApiModel):
    start: datetime
    questions: int
    p50_ms: int | None = Field(description="Null when nothing was replied to.")
    p95_ms: int | None


class TraceStats(ApiModel):
    """Every channel but eval. Percentiles are the nearest rank, over questions that got a
    reply."""

    questions: int
    p50_ms: int | None
    p95_ms: int | None
    average_cost_usd: float | None
    total_cost_usd: float
    bucket: Literal["hour", "day"]
    latency: list[LatencyBucket]


# Evaluation


class Share(ApiModel):
    hits: int
    of: int


class EvalScores(ApiModel):
    recall_at5: Share
    mrr: float
    answer_accuracy: Share
    citation_match: Share
    refusal_precision: Share
    refusal_recall: Share


class EvalRun(ApiModel):
    run_id: str
    started_at: datetime
    commit: str
    model: str
    change: str
    question_count: int
    cost_usd: float
    scores: EvalScores
    mode: Literal["real", "fake"] = Field(
        description="`fake` runs used stand-in models: their scores say nothing about quality."
    )
    subset: Literal["full", "smoke"]


class EvalResult(ApiModel):
    question_id: str
    question: str
    type: QuestionType
    expected_document: str | None
    rank: int | None
    refused: bool
    verdict: Verdict | None
    quotes_verified: bool | None
    trace: TraceSummary


class EvalRunDetail(EvalRun):
    results: list[EvalResult]


class EvalQuote(ApiModel):
    chunk_id: str | None
    document_title: str | None
    quote: str
    verified: bool


class EvalRetrievedChunk(RetrievedChunk):
    text: str
    expected: bool


class EvalQuestionDetail(EvalResult):
    expected_answer: str
    actual_answer: str | None
    quotes: list[EvalQuote]
    retrieved: list[EvalRetrievedChunk]
    judge_reason: str


# Settings


class AnswerSettings(ApiModel):
    model: str
    confidence_threshold: float = Field(ge=0, le=1)
    top_k: int = Field(ge=1, le=50)


class AnswerModel(ApiModel):
    model_id: str
    name: str
    note: str


class AnswerSettingsOverview(ApiModel):
    settings: AnswerSettings
    models: list[AnswerModel]


class AccessGroup(ApiModel):
    group_id: str
    name: str


class Person(ApiModel):
    """A demo person (D12): whose access the page uses, not a signed-in account."""

    person_id: str
    name: str
    group_ids: list[str]
    is_admin: bool


class DemoPeople(ApiModel):
    people: list[Person]
    groups: list[AccessGroup]
    default_person_id: str = Field(description="Whom the API asks as when the page names no one.")


class DocumentGroups(ApiModel):
    group_ids: list[str] = Field(description="With none, no one can read the document.")


class AccessDocument(DocumentSummary):
    group_ids: list[str]


class AccessOverview(ApiModel):
    groups: list[AccessGroup]
    people: list[Person]
    documents: list[AccessDocument]


class SlackConnection(ApiModel):
    connected: bool


class ServiceKey(ApiModel):
    variable: str
    service: str
    is_set: bool = Field(description="The value itself is never sent.")


class Connections(ApiModel):
    slack: SlackConnection
    keys: list[ServiceKey]
