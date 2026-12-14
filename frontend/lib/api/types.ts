// Hand-written until the API exists (S1). M3 replaces this file with types
// generated from FastAPI's OpenAPI schema.

export type DocumentKind = "pdf" | "help-page" | "markdown" | "html";

export interface DocumentSummary {
  documentId: string;
  title: string;
  kind: DocumentKind;
  /** File name for an uploaded file, address for a help-centre page. */
  source: string;
}

export type DocumentStatus =
  | { state: "ready" }
  | { state: "processing" }
  | { state: "failed"; reason: string };

/** A document as the library shows it. */
export interface LibraryDocument extends DocumentSummary {
  /** Pages for a PDF, sections for everything else. Null until it has been read. */
  extent: { unit: "page" | "section"; count: number } | null;
  chunkCount: number | null;
  sizeBytes: number;
  /** ISO 8601. */
  addedAt: string;
  /** ISO 8601 time of the last successful read, or null if it has not happened yet. */
  lastSyncedAt: string | null;
  status: DocumentStatus;
}

export interface DocumentChunk {
  chunkId: string;
  page: number | null;
  heading: string | null;
  text: string;
}

/** News about one file passed to `uploadDocuments`, found by its position in that list. */
export type UploadUpdate = { index: number } & (
  | { state: "uploading"; /** 0 to 1. */ progress: number }
  | { state: "done" }
  | { state: "failed"; reason: string; retryable: boolean }
);

/** The help centre, read from its sitemap. */
export interface HelpCentreSource {
  sitemapUrl: string;
  pagesFound: number;
  /** ISO 8601. */
  lastSyncedAt: string;
}

export interface SyncResult {
  source: HelpCentreSource;
  newPages: number;
}

export interface Question {
  text: string;
}

export interface ExampleQuestion extends Question {
  id: string;
}

/** What the Ask screen shows before a question has been asked. */
export interface AskOverview {
  organisation: string;
  documents: DocumentSummary[];
  exampleQuestions: ExampleQuestion[];
}

/** An exact piece of text from one chunk of one document. */
export interface Passage {
  chunkId: string;
  documentId: string;
  documentTitle: string;
  /** PDF page number, or null for sources without pages. */
  page: number | null;
  /** Section heading, or null when the source has none. */
  heading: string | null;
  quote: string;
  /** Character offsets of `quote` within the chunk text. */
  startOffset: number;
  endOffset: number;
}

export interface Citation extends Passage {
  /** The number shown in the answer. */
  marker: number;
}

export interface Sentence {
  text: string;
  /** Markers of the citations that back this sentence. */
  markers: number[];
}

/** The steps every question goes through, in order. */
export type Stage = "embed" | "retrieve" | "generate" | "check";

/** What one question cost and how long each stage took. */
export interface TraceSummary {
  costUsd: number;
  latencyMs: Record<Stage, number>;
}

export interface Answer {
  status: "answered";
  question: Question;
  sentences: Sentence[];
  citations: Citation[];
  trace: TraceSummary;
}

/** The "I don't know" result. */
export interface Refusal {
  status: "unknown";
  question: Question;
  /** Why the closest passages were not enough. */
  reason: string;
  closest: Passage[];
  trace: TraceSummary;
}

export type AskResult = Answer | Refusal;

/** A chunk with the text around it, for reading a quote in context. */
export interface SourcePassage {
  chunkId: string;
  documentId: string;
  documentTitle: string;
  documentKind: DocumentKind;
  source: string;
  page: number | null;
  heading: string | null;
  before: string;
  text: string;
  after: string;
}

/** A chunk the search brought back for a question. */
export interface RetrievedChunk {
  /** 1 is the closest match. */
  rank: number;
  chunkId: string;
  documentTitle: string;
  page: number | null;
  heading: string | null;
  /** The answer quotes this chunk. */
  cited: boolean;
}

export type QuestionType = "answerable" | "unanswerable";

/** The judge's view of an answer. */
export type Verdict = "correct" | "partial" | "wrong";

/** A share of something, kept as counts so a screen can say "13 of 14". */
export interface Share {
  hits: number;
  of: number;
}

export interface EvalScores {
  /** Answerable questions whose passage ranked in the top 5. */
  recallAt5: Share;
  /** Mean reciprocal rank over the answerable questions, 0 to 1. */
  mrr: number;
  /** Answerable questions the judge marked correct. */
  answerAccuracy: Share;
  /** Answers whose every quote was found word for word. */
  citationMatch: Share;
  /** "I don't know" replies given to unanswerable questions. */
  refusalPrecision: Share;
  /** Unanswerable questions that got "I don't know". */
  refusalRecall: Share;
}

/** One pass over the fixed question set. */
export interface EvalRun {
  runId: string;
  /** ISO 8601. */
  startedAt: string;
  /** Short git commit id. */
  commit: string;
  model: string;
  /** What was different from the run before. */
  change: string;
  questionCount: number;
  /** Answering and judging together. */
  costUsd: number;
  scores: EvalScores;
}

export interface EvalResult {
  questionId: string;
  question: string;
  type: QuestionType;
  /** Title of the document that answers it, or null when none does. */
  expectedDocument: string | null;
  /** Where the expected passage ranked, or null when it was not retrieved or there is none. */
  rank: number | null;
  /** True when the reply was "I don't know". */
  refused: boolean;
  /** Null when there is no answer to judge. */
  verdict: Verdict | null;
  /** Whether every quote was found word for word, or null when there was no answer. */
  quotesVerified: boolean | null;
  trace: TraceSummary;
}

export interface EvalRunDetail extends EvalRun {
  results: EvalResult[];
}

export interface EvalQuestionDetail extends EvalResult {
  expectedAnswer: string;
  /** Null when the reply was "I don't know". */
  actualAnswer: string | null;
  quotes: { chunkId: string; documentTitle: string; quote: string; verified: boolean }[];
  retrieved: (RetrievedChunk & { text: string; expected: boolean })[];
  judgeReason: string;
}

export type Channel = "web" | "slack";

export type TracePeriod = "today" | "7d" | "30d";

/** One question as the Traces list shows it. */
export interface TraceRecord extends TraceSummary {
  traceId: string;
  /** ISO 8601. */
  askedAt: string;
  question: string;
  channel: Channel;
  outcome: AskResult["status"];
}

/** Latency for one hour or one day. */
export interface LatencyBucket {
  /** ISO 8601 start of the hour or day. */
  start: string;
  questions: number;
  /** Null when nothing was asked. */
  p50Ms: number | null;
  p95Ms: number | null;
}

/** Totals for one period. */
export interface TraceStats {
  questions: number;
  p50Ms: number | null;
  p95Ms: number | null;
  averageCostUsd: number | null;
  totalCostUsd: number;
  bucket: "hour" | "day";
  latency: LatencyBucket[];
}

export interface StageDetail {
  stage: Stage;
  /** Null for the stages that call no model. */
  model: string | null;
  tokensIn: number | null;
  tokensOut: number | null;
  costUsd: number;
}

export interface TraceDetail extends TraceRecord {
  stages: StageDetail[];
  retrieved: RetrievedChunk[];
}

export interface AnswerSettings {
  /** Id of the model that writes answers, one of the offered models. */
  model: string;
  /** 0 to 1. If the best passage scores below this, the reply is "I don't know". */
  confidenceThreshold: number;
  /** How many passages the search hands to the model. */
  topK: number;
}

export interface AnswerModel {
  modelId: string;
  name: string;
  /** One line on what choosing it changes. */
  note: string;
}

export interface AnswerSettingsOverview {
  settings: AnswerSettings;
  models: AnswerModel[];
}

export interface AccessGroup {
  groupId: string;
  name: string;
}

export interface Person {
  personId: string;
  name: string;
  groupIds: string[];
}

export interface AccessDocument extends DocumentSummary {
  /** The groups that can search it. */
  groupIds: string[];
}

export interface AccessOverview {
  groups: AccessGroup[];
  people: Person[];
  /** Only documents that have been read, since no others can be searched. */
  documents: AccessDocument[];
}

/** A key the server needs. Only whether it is set ever reaches the browser. */
export interface ServiceKey {
  /** Name of the environment variable. */
  variable: string;
  service: string;
  isSet: boolean;
}

export interface Connections {
  slack: { connected: boolean };
  keys: ServiceKey[];
}

export interface ApiClient {
  getAskOverview(): Promise<AskOverview>;
  ask(question: string): Promise<AskResult>;
  getSourcePassage(chunkId: string): Promise<SourcePassage>;
  listDocuments(): Promise<LibraryDocument[]>;
  /** The opening chunks of one document, in reading order. */
  getFirstChunks(documentId: string): Promise<DocumentChunk[]>;
  uploadDocuments(files: File[], onUpdate: (update: UploadUpdate) => void): Promise<void>;
  getSource(): Promise<HelpCentreSource>;
  syncSource(): Promise<SyncResult>;
  /** Newest first. */
  listEvalRuns(): Promise<EvalRun[]>;
  getEvalRun(runId: string): Promise<EvalRunDetail>;
  getEvalQuestion(runId: string, questionId: string): Promise<EvalQuestionDetail>;
  getTraceSummary(period: TracePeriod): Promise<TraceStats>;
  /** Newest first. */
  listTraces(period: TracePeriod): Promise<TraceRecord[]>;
  getTrace(traceId: string): Promise<TraceDetail>;
  getAnswerSettings(): Promise<AnswerSettingsOverview>;
  /** Resolves with the settings as stored. */
  saveAnswerSettings(settings: AnswerSettings): Promise<AnswerSettings>;
  getAccess(): Promise<AccessOverview>;
  /** Ids of the documents a search by this person can return. */
  getSearchableDocuments(personId: string): Promise<string[]>;
  getConnections(): Promise<Connections>;
}
