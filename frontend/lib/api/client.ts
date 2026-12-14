// What the screens can ask for. `./mocks` and `./http` both do all of it. The data types come
// from the API's schema (./types.ts, generated); only what exists on this side alone is here.
import type {
  About,
  AccessDocument,
  AccessOverview,
  AnswerSettings,
  AnswerSettingsOverview,
  AskOverview,
  AskResult,
  Connections,
  DemoPeople,
  DocumentChunk,
  EvalQuestionDetail,
  EvalRun,
  EvalRunDetail,
  HelpCentreSource,
  LibraryDocument,
  SourcePassage,
  SyncStatus,
  TraceDetail,
  TracePeriod,
  TraceRecord,
  TraceStats,
} from "./types";

/** News about one file passed to `uploadDocuments`, found by its position in that list. */
export type UploadUpdate = { index: number } & (
  | { state: "uploading"; /** 0 to 1. */ progress: number }
  | { state: "done" }
  | { state: "failed"; reason: string; retryable: boolean }
);

/** How a finished sync of the help centre went. */
export type SyncResult = Pick<SyncStatus, "source" | "newPages" | "removedPages">;

export interface ApiClient {
  getAskOverview(): Promise<AskOverview>;
  ask(question: string): Promise<AskResult>;
  getSourcePassage(chunkId: string): Promise<SourcePassage>;
  listDocuments(): Promise<LibraryDocument[]>;
  /** The opening chunks of one document, in reading order. */
  getFirstChunks(documentId: string): Promise<DocumentChunk[]>;
  uploadDocuments(files: File[], onUpdate: (update: UploadUpdate) => void): Promise<void>;
  getSource(): Promise<HelpCentreSource>;
  /** Resolves when the sync has finished. */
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
  /** Groups, people and documents: every document for the administrator, else those the person
   * may read. */
  getAccess(): Promise<AccessOverview>;
  /** Administrator only. Resolves with the document as stored. */
  setDocumentGroups(documentId: string, groupIds: string[]): Promise<AccessDocument>;
  /** Ids of the documents a search by this person can return. */
  getSearchableDocuments(personId: string): Promise<string[]>;
  /** The demo people the switcher offers (D12): not accounts, and no sign-in. */
  listPeople(): Promise<DemoPeople>;
  getConnections(): Promise<Connections>;
  /** Whether this is the public demo, in which nothing can be changed (D11). */
  getAbout(): Promise<About>;
}
