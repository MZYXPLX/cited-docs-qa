// The real client: each ApiClient function against the back end. The `ApiClient` annotation on
// `api` is the check that none is missing, since the file would not type-check without it.
import type { ApiClient, UploadUpdate } from "./client";
import { NotFoundError, TooManyRequestsError } from "./errors";
import { personHeader } from "./person";
import type { SyncStatus, TracePeriod } from "./types";
import { visitorHeader } from "./visitor";

const BASE = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").replace(/\/+$/, "");
const UNREACHABLE = `No reply from the answering service at ${BASE}. Check that it is running.`;
const SYNC_POLL_MS = 1000;
/** As many as the API will list at once. */
const MOST_TRACES = 1000;

/** Sent with every request: whom the page asks as, and which browser is asking. */
const identity = () => ({ ...personHeader(), ...visitorHeader() });

/** What the API said went wrong. A status code means nothing to the reader, so none is shown. */
function problem(status: number, body: string) {
  try {
    const { detail } = JSON.parse(body) as { detail?: unknown };
    if (typeof detail === "string") return detail;
  } catch {
    // Not JSON: a proxy's error page, for instance.
  }
  return status === 429
    ? "Too many questions just now. Try again shortly."
    : "The answering service could not do that. Try again shortly.";
}

/** The `Retry-After` header as the API sends it, in seconds. */
function seconds(header: string | null) {
  const wait = Number(header);
  return wait > 0 && Number.isFinite(wait) ? wait : null;
}

/** `gone` lists the statuses that mean the thing asked for is not there. */
async function request<T>(path: string, init: RequestInit = {}, gone = [404]): Promise<T> {
  let response: Response;
  let body: string;
  try {
    const headers = { ...identity(), ...(init.headers as Record<string, string> | undefined) };
    response = await fetch(BASE + path, { cache: "no-store", ...init, headers });
    body = await response.text();
  } catch {
    throw new Error(UNREACHABLE);
  }
  if (!response.ok) {
    if (response.status === 429) {
      throw new TooManyRequestsError(problem(429, body), seconds(response.headers.get("retry-after")));
    }
    const Failure = gone.includes(response.status) ? NotFoundError : Error;
    throw new Failure(problem(response.status, body));
  }
  return JSON.parse(body) as T;
}

function send<T>(method: "POST" | "PUT", path: string, data?: unknown) {
  const json = { headers: { "content-type": "application/json" }, body: JSON.stringify(data) };
  return request<T>(path, data === undefined ? { method } : { method, ...json });
}

const id = encodeURIComponent;

/** Days and hours are counted where the reader is. */
function when(period: TracePeriod) {
  return new URLSearchParams({ period, tz: Intl.DateTimeFormat().resolvedOptions().timeZone });
}

/** One file to one request, so that each has its own progress and its own reason for failing.
 * XMLHttpRequest, because fetch does not report how much has been sent. */
function upload(file: File, index: number, onUpdate: (update: UploadUpdate) => void) {
  return new Promise<void>((resolve) => {
    const failed = (reason: string, retryable: boolean) => {
      onUpdate({ index, state: "failed", reason, retryable });
      resolve();
    };
    const call = new XMLHttpRequest();
    call.upload.onprogress = (event) => {
      if (event.lengthComputable) onUpdate({ index, state: "uploading", progress: event.loaded / event.total });
    };
    call.onload = () => {
      // A file the API refuses will be refused again; a fault on its side may pass.
      if (call.status >= 300) return failed(problem(call.status, call.responseText), call.status >= 500);
      onUpdate({ index, state: "done" });
      resolve();
    };
    call.onerror = () => failed(UNREACHABLE, true);
    const form = new FormData();
    form.append("file", file);
    call.open("POST", `${BASE}/documents`);
    for (const [name, value] of Object.entries(identity())) call.setRequestHeader(name, value);
    call.send(form);
  });
}

export const api: ApiClient = {
  getAskOverview: () => request("/overview/ask"),
  ask: (question) => send("POST", "/ask", { question }),
  // 422 is what a mangled id in a link gets, and there is no passage behind that either.
  getSourcePassage: (chunkId) => request(`/passages/${id(chunkId)}`, {}, [404, 422]),

  listDocuments: () => request("/documents"),
  getFirstChunks: (documentId) => request(`/documents/${id(documentId)}/chunks`),
  async uploadDocuments(files, onUpdate) {
    await Promise.all(files.map((file, index) => upload(file, index, onUpdate)));
  },
  getSource: () => request("/source"),
  async syncSource() {
    let sync = await send<SyncStatus>("POST", "/source/sync");
    while (sync.state === "running") {
      await new Promise((resolve) => setTimeout(resolve, SYNC_POLL_MS));
      sync = await request<SyncStatus>("/source/sync");
    }
    // "idle" here means the API restarted while it was reading.
    if (sync.state !== "done") throw new Error(sync.reason ?? "The sync stopped. Try again.");
    return { source: sync.source, newPages: sync.newPages, removedPages: sync.removedPages };
  },

  listEvalRuns: () => request("/eval/runs"),
  getEvalRun: (runId) => request(`/eval/runs/${id(runId)}`),
  getEvalQuestion: (runId, questionId) => request(`/eval/runs/${id(runId)}/questions/${id(questionId)}`),

  getTraceSummary: (period) => request(`/traces/summary?${when(period)}`),
  listTraces: (period) => request(`/traces?${when(period)}&limit=${MOST_TRACES}`),
  getTrace: (traceId) => request(`/traces/${id(traceId)}`),

  getAnswerSettings: () => request("/settings"),
  saveAnswerSettings: (settings) => send("PUT", "/settings", settings),
  getAccess: () => request("/access"),
  setDocumentGroups: (documentId, groupIds) =>
    send("PUT", `/access/documents/${id(documentId)}`, { groupIds }),
  getSearchableDocuments: (personId) => request(`/access/people/${id(personId)}/documents`),
  listPeople: () => request("/people"),
  getConnections: () => request("/connections"),
  getAbout: () => request("/about"),
};
