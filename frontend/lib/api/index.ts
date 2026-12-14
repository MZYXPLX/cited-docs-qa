// The one data layer. Screens import from here and nowhere deeper.
import type { ApiClient, UploadUpdate } from "./client";
import type { AnswerSettings, TracePeriod } from "./types";

export type * from "./client";
export { NotFoundError, TooManyRequestsError } from "./errors";
export { choosePerson, chosenPersonId, personVersion, subscribeToPerson } from "./person";
export type * from "./types";

/** True when NEXT_PUBLIC_USE_MOCKS=1 (see .env.development): all data is invented. */
export const usingSampleData = process.env.NEXT_PUBLIC_USE_MOCKS === "1";

async function client(): Promise<ApiClient> {
  const { api } = usingSampleData ? await import("./mocks") : await import("./http");
  return api;
}

export async function getAskOverview() {
  return (await client()).getAskOverview();
}

export async function ask(question: string) {
  return (await client()).ask(question);
}

export async function getSourcePassage(chunkId: string) {
  return (await client()).getSourcePassage(chunkId);
}

export async function listDocuments() {
  return (await client()).listDocuments();
}

export async function getFirstChunks(documentId: string) {
  return (await client()).getFirstChunks(documentId);
}

export async function uploadDocuments(files: File[], onUpdate: (update: UploadUpdate) => void) {
  return (await client()).uploadDocuments(files, onUpdate);
}

export async function getSource() {
  return (await client()).getSource();
}

export async function syncSource() {
  return (await client()).syncSource();
}

export async function listEvalRuns() {
  return (await client()).listEvalRuns();
}

export async function getEvalRun(runId: string) {
  return (await client()).getEvalRun(runId);
}

export async function getEvalQuestion(runId: string, questionId: string) {
  return (await client()).getEvalQuestion(runId, questionId);
}

export async function getTraceSummary(period: TracePeriod) {
  return (await client()).getTraceSummary(period);
}

export async function listTraces(period: TracePeriod) {
  return (await client()).listTraces(period);
}

export async function getTrace(traceId: string) {
  return (await client()).getTrace(traceId);
}

export async function getAnswerSettings() {
  return (await client()).getAnswerSettings();
}

export async function saveAnswerSettings(settings: AnswerSettings) {
  return (await client()).saveAnswerSettings(settings);
}

export async function getAccess() {
  return (await client()).getAccess();
}

export async function setDocumentGroups(documentId: string, groupIds: string[]) {
  return (await client()).setDocumentGroups(documentId, groupIds);
}

export async function getSearchableDocuments(personId: string) {
  return (await client()).getSearchableDocuments(personId);
}

export async function listPeople() {
  return (await client()).listPeople();
}

export async function getAbout() {
  return (await client()).getAbout();
}

export async function getConnections() {
  return (await client()).getConnections();
}
