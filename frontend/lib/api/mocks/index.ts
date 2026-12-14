import type { ApiClient } from "../client";
import type { Refusal } from "../types";
import { about, takeQuestion } from "./demo";
import { chunks, findChunk, findDocument, organisation, quoteFrom } from "./documents";
import { evalQuestion, evalRun, evalRuns } from "./evals";
import { currentSource, listRecords, openingChunks, sync, uploadOne } from "./library";
import { tokens, traceSummary } from "./models";
import { preparedResults } from "./results";
import {
  access,
  answerSettings,
  canRead,
  connections,
  demoPeople,
  searchable,
  storeDocumentGroups,
  storeSettings,
} from "./settings";
import { findTrace, traceStats, tracesIn } from "./traces";

/** Long enough to see the searching state. */
const ASK_DELAY_MS = 1200;
const PASSAGE_DELAY_MS = 200;
const SAVE_DELAY_MS = 600;

const wait = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

const words = (text: string) => text.toLowerCase().replace(/['’]/g, "").match(/[a-z0-9]+/g) ?? [];

const sameQuestion = (a: string, b: string) => words(a).join(" ") === words(b).join(" ");

const COMMON_WORDS = new Set(
  "the and for can what how does will with are you your our when should long much many get any about from this that there have has need".split(
    " ",
  ),
);

/** A typed question with no prepared result gets "I don't know" and the nearest passages by shared words. */
function unmatched(question: string): Refusal {
  const asked = new Set(words(question).filter((w) => w.length > 2 && !COMMON_WORDS.has(w)));
  const closest = chunks
    .map((chunk) => ({ chunk, shared: new Set(words(chunk.text).filter((w) => asked.has(w))).size }))
    .sort((a, b) => b.shared - a.shared)
    .slice(0, 2)
    .map(({ chunk }) => quoteFrom(chunk.chunkId, chunk.text));

  return {
    status: "unknown",
    question: { text: question },
    reason:
      "This preview only has prepared answers for the example questions. These passages share the most words with yours.",
    closest,
    trace: traceSummary(tokens(12, 1600, 38), { embed: 85, retrieve: 45, generate: 560, check: 0 }),
  };
}

export const api: ApiClient = {
  async getAskOverview() {
    return {
      organisation,
      // Only documents that have been read can be quoted.
      documents: listRecords().filter(
        (document) => document.status.state === "ready" && canRead(document.documentId),
      ),
      exampleQuestions: preparedResults.map(({ id, result }) => ({ id, text: result.question.text })),
    };
  },

  async ask(question) {
    takeQuestion(question);
    await wait(ASK_DELAY_MS);
    const prepared = preparedResults.find(({ result }) => sameQuestion(result.question.text, question));
    return prepared ? prepared.result : unmatched(question);
  },

  async getSourcePassage(chunkId) {
    await wait(PASSAGE_DELAY_MS);
    const { documentId, page, heading, before, text, after } = findChunk(chunkId);
    const { title, kind, source } = findDocument(documentId);
    return {
      chunkId,
      documentId,
      documentTitle: title,
      documentKind: kind,
      source,
      page,
      heading,
      before,
      text,
      after,
    };
  },

  async listDocuments() {
    return listRecords().filter((document) => canRead(document.documentId));
  },

  async getFirstChunks(documentId) {
    await wait(PASSAGE_DELAY_MS);
    return openingChunks(documentId);
  },

  async uploadDocuments(files, onUpdate) {
    await Promise.all(files.map((file, index) => uploadOne(file, index, onUpdate)));
  },

  async getSource() {
    return currentSource();
  },

  syncSource: sync,

  async listEvalRuns() {
    return evalRuns();
  },

  async getEvalRun(runId) {
    await wait(PASSAGE_DELAY_MS);
    return evalRun(runId);
  },

  async getEvalQuestion(runId, questionId) {
    await wait(PASSAGE_DELAY_MS);
    return evalQuestion(runId, questionId);
  },

  async getTraceSummary(period) {
    return traceStats(period);
  },

  async listTraces(period) {
    return tracesIn(period);
  },

  async getTrace(traceId) {
    await wait(PASSAGE_DELAY_MS);
    return findTrace(traceId);
  },

  async getAnswerSettings() {
    return answerSettings();
  },

  async saveAnswerSettings(settings) {
    await wait(SAVE_DELAY_MS);
    return storeSettings(settings);
  },

  async getAccess() {
    return access();
  },

  async setDocumentGroups(documentId, groupIds) {
    await wait(SAVE_DELAY_MS);
    return storeDocumentGroups(documentId, groupIds);
  },

  async getSearchableDocuments(personId) {
    await wait(PASSAGE_DELAY_MS);
    return searchable(personId);
  },

  async listPeople() {
    return demoPeople();
  },

  async getConnections() {
    return connections();
  },

  async getAbout() {
    return about();
  },
};
