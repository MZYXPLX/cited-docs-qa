"use client";

import { Suspense, useEffect, useLayoutEffect, useRef, useState } from "react";
import { ask, getAskOverview, usingSampleData, type AskOverview, type AskResult } from "@/lib/api";
import { AnswerView } from "./answer-view";
import { DocumentList } from "./document-list";
import { count } from "./format";
import { forgetLinkedPassage, LinkedPassage } from "./linked-passage";
import { QuestionForm } from "./question-form";
import { QuestionList } from "./question-list";
import { RefusalView } from "./refusal-view";
import { Searching } from "./searching";
import { SourcePanel, type Selection } from "./source-panel";

type Request =
  | { status: "idle" }
  | { status: "searching"; question: string }
  | { status: "done"; result: AskResult }
  | { status: "failed"; question: string; message: string };

const message = (error: unknown) => (error instanceof Error ? error.message : "Something went wrong.");

function announcement(request: Request) {
  if (request.status === "searching") return "Searching the documents";
  if (request.status === "failed") return "No answer could be fetched";
  if (request.status === "idle") return "";
  const { result } = request;
  return result.status === "answered"
    ? `Answer ready with ${count(result.citations.length, "source")}`
    : "I don’t know. The documents do not cover this.";
}

export function AskScreen() {
  const [overview, setOverview] = useState<AskOverview | null>(null);
  const [overviewError, setOverviewError] = useState<string | null>(null);
  const [draft, setDraft] = useState("");
  const [request, setRequest] = useState<Request>({ status: "idle" });
  const [selection, setSelection] = useState<Selection | null>(null);
  const opener = useRef<HTMLElement | null>(null);
  const results = useRef<HTMLElement>(null);

  useEffect(() => {
    getAskOverview().then(setOverview, (error) => setOverviewError(message(error)));
  }, []);

  // Next keeps this page's state when you leave it, so close the panel on the way out.
  useLayoutEffect(() => () => setSelection(null), []);

  async function submit(text: string) {
    const question = text.trim();
    if (!question || request.status === "searching") return;
    closePanel();
    setDraft("");
    setRequest({ status: "searching", question });
    window.scrollTo({ top: 0 });
    try {
      setRequest({ status: "done", result: await ask(question) });
    } catch (error) {
      setRequest({ status: "failed", question, message: message(error) });
    }
  }

  /** For buttons that disappear once used: keep keyboard focus on the result. */
  function pick(question: string) {
    results.current?.focus({ preventScroll: true });
    void submit(question);
  }

  function open(next: Selection, from: HTMLElement) {
    opener.current = from;
    setSelection(next);
  }

  function openLinked(chunkId: string) {
    // Nothing on the page opened this one, so closing it puts focus at the top of the content.
    opener.current = document.getElementById("content");
    setSelection({ tone: "linked", chunkId, marker: null });
  }

  function closePanel() {
    setSelection(null);
    forgetLinkedPassage();
  }

  function returnFocus() {
    const control = opener.current;
    if (!control) return;
    // Tells a citation marker not to pop its tooltip over the answer.
    control.dataset.returned = "true";
    control.focus();
  }

  const asked =
    request.status === "done" ? request.result.question.text : request.status === "idle" ? null : request.question;
  const others = overview?.exampleQuestions.filter((question) => question.text !== asked) ?? [];

  return (
    <div className={`transition-[padding] duration-200 ${selection ? "lg:pr-panel" : ""}`}>
      <main className="mx-auto max-w-reading px-4 pt-8 pb-20 md:px-6 md:pt-14">
        {asked === null && (
          <div className="mb-8">
            <h1 className="font-serif text-display md:text-display-lg">
              {overview ? `Ask ${overview.organisation}’s documents` : "Ask your documents"}
            </h1>
            <p className="mt-3 text-body text-ink-muted">
              Each answer quotes the passage it came from. If the documents do not cover your question, it says so.
            </p>
            {usingSampleData && overview && (
              <p className="mt-2 text-ui text-ink-muted">
                Sample data: {overview.organisation} and its documents are invented.
              </p>
            )}
          </div>
        )}
        {asked !== null && <h1 className="sr-only">Ask</h1>}

        <QuestionForm value={draft} searching={request.status === "searching"} onChange={setDraft} onSubmit={submit} />

        <p role="status" className="sr-only">
          {announcement(request)}
        </p>

        <section ref={results} tabIndex={-1} aria-label="Result" className="outline-none">
          {asked !== null && <h2 className="mt-10 text-question font-semibold text-balance">{asked}</h2>}

          {request.status === "searching" && <Searching documentCount={overview?.documents.length ?? 0} />}

          {request.status === "failed" && (
            <div className="mt-5">
              <p className="text-body">No answer this time. {request.message}</p>
              <button
                type="button"
                onClick={() => pick(request.question)}
                className="mt-3 h-9 rounded-md border border-line-strong px-3 text-ui font-medium hover:bg-accent-wash"
              >
                Try again
              </button>
            </div>
          )}

          {request.status === "done" &&
            (request.result.status === "answered" ? (
              <AnswerView
                key={asked}
                answer={request.result}
                openMarker={selection?.marker ?? null}
                onOpen={(citation, from) => open({ passage: citation, tone: "evidence", marker: citation.marker }, from)}
              />
            ) : (
              <RefusalView
                refusal={request.result}
                openChunkId={selection?.tone === "near" ? selection.passage.chunkId : null}
                onOpen={(passage, from) => open({ passage, tone: "near", marker: null }, from)}
              />
            ))}
        </section>

        {overviewError && asked === null && <p className="mt-8 text-body">{overviewError}</p>}

        {overview && request.status !== "searching" && (
          <div className="mt-12 space-y-10">
            <QuestionList
              title={asked === null ? "Questions to try" : "Try another question"}
              questions={others}
              onPick={pick}
            />
            {asked === null && <DocumentList documents={overview.documents} />}
          </div>
        )}
      </main>

      <SourcePanel selection={selection} onClose={closePanel} onReturnFocus={returnFocus} />
      <Suspense fallback={null}>
        <LinkedPassage onLink={openLinked} />
      </Suspense>
    </div>
  );
}
