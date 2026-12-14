// Hand-written until the API exists (S1). M3 replaces this file with types
// generated from FastAPI's OpenAPI schema.

export type DocumentKind = "pdf" | "help-page";

export interface DocumentSummary {
  documentId: string;
  title: string;
  kind: DocumentKind;
  /** File name for a PDF, address for a help-centre page. */
  source: string;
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
}
