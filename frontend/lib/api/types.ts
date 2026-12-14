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

export interface TraceSummary {
  costUsd: number;
  latencyMs: {
    embed: number;
    retrieve: number;
    generate: number;
    check: number;
  };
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
}
