// The real client. It is filled in when the screens are connected to the API (M3).
import type { ApiClient } from "./types";

function notConnected(): Promise<never> {
  return Promise.reject(new Error("The answering service is not connected yet."));
}

export const api: ApiClient = {
  getAskOverview: notConnected,
  ask: notConnected,
  getSourcePassage: notConnected,
  listDocuments: notConnected,
  getFirstChunks: notConnected,
  uploadDocuments: notConnected,
  getSource: notConnected,
  syncSource: notConnected,
  listEvalRuns: notConnected,
  getEvalRun: notConnected,
  getEvalQuestion: notConnected,
  getTraceSummary: notConnected,
  listTraces: notConnected,
  getTrace: notConnected,
  getAnswerSettings: notConnected,
  saveAnswerSettings: notConnected,
  getAccess: notConnected,
  getSearchableDocuments: notConnected,
  getConnections: notConnected,
};
