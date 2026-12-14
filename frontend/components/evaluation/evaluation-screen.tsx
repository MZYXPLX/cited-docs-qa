"use client";

import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import { message } from "@/components/documents/format";
import { getEvalRun, listEvalRuns, usingSampleData, type EvalRun, type EvalRunDetail } from "@/lib/api";
import { QuestionPanel } from "./question-panel";
import { QuestionTable } from "./question-table";
import { RunHistory } from "./run-history";
import { ScoreCards } from "./score-cards";

export function EvaluationScreen() {
  const [runs, setRuns] = useState<EvalRun[] | null>(null);
  /** The run picked, or null for the newest. */
  const [pickedId, setPickedId] = useState<string | null>(null);
  const [detail, setDetail] = useState<EvalRunDetail | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);
  const [openId, setOpenId] = useState<string | null>(null);
  const opener = useRef<HTMLElement | null>(null);

  useEffect(() => {
    listEvalRuns().then(setRuns, (error) => setLoadError(message(error)));
  }, [attempt]);

  const index = runs ? Math.max(0, runs.findIndex((run) => run.runId === pickedId)) : 0;
  const run = runs?.[index] ?? null;
  const runId = run?.runId ?? null;
  // Scores are only comparable between runs of the same questions with the same kind of models.
  const previous =
    runs?.slice(index + 1).find((other) => other.mode === run?.mode && other.subset === run?.subset) ?? null;

  useEffect(() => {
    if (!runId) return;
    let current = true;
    getEvalRun(runId).then(
      (loaded) => {
        if (!current) return;
        setDetail(loaded);
        setLoadError(null);
      },
      (error) => current && setLoadError(message(error)),
    );
    return () => {
      current = false;
    };
  }, [runId, attempt]);

  // Next keeps this page's state when you leave it, so close the panel on the way out.
  useLayoutEffect(() => () => setOpenId(null), []);

  const retry = useCallback(() => {
    setLoadError(null);
    setAttempt((n) => n + 1);
  }, []);

  const result = detail?.results.find((other) => other.questionId === openId) ?? null;
  const shownRun = runs?.find((other) => other.runId === detail?.runId) ?? null;

  return (
    <div className={`transition-[padding] duration-200 ${result ? "lg:pr-panel" : ""}`}>
      <main className="@container mx-auto max-w-board px-4 pt-8 pb-20 md:px-6 md:pt-14">
        <h1 className="font-serif text-display md:text-display-lg">Evaluation</h1>
        <p className="mt-3 max-w-prose text-body text-ink-muted">
          The same questions are asked after every change. Some are answered by the documents and some are not, so both
          answering and saying “I don’t know” are scored.
        </p>
        {usingSampleData && (
          <p className="mt-2 text-ui text-ink-muted">Sample data: these runs and scores are invented, not measured.</p>
        )}

        {loadError && (
          <div className="mt-10">
            <p className="text-body">The evaluation could not be loaded. {loadError}</p>
            <button
              type="button"
              onClick={retry}
              className="mt-3 h-9 rounded-md border border-line-strong px-3 text-ui font-medium hover:bg-accent-wash"
            >
              Try again
            </button>
          </div>
        )}

        {runs && run ? (
          <>
            <RunHistory runs={runs} selected={run} onSelect={setPickedId} />
            {run.mode === "fake" && (
              <p className="mt-4 text-ui text-ink-muted">
                This run used stand-in models. It checks that the evaluation works, not how good the answers are.
              </p>
            )}
            <ScoreCards run={run} previous={previous} />
            {detail && (
              // The last table stays in place, faded, while another run loads.
              <div className={detail.runId === run.runId ? "" : "opacity-60"}>
                <QuestionTable
                  results={detail.results}
                  openId={openId}
                  onOpen={(questionId, from) => {
                    opener.current = from;
                    setOpenId(questionId);
                  }}
                />
              </div>
            )}
          </>
        ) : (
          !loadError && (
            <p role="status" className="mt-10 text-ui text-ink-muted">
              {runs ? "No runs yet." : "Loading the runs"}
            </p>
          )
        )}
      </main>

      <QuestionPanel
        selection={result && shownRun ? { run: shownRun, result } : null}
        onClose={() => setOpenId(null)}
        onReturnFocus={() => opener.current?.focus()}
      />
    </div>
  );
}
