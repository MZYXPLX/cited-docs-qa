"use client";

import { Dialog } from "radix-ui";
import { useEffect, useState } from "react";
import { cost, location, seconds } from "@/components/ask/format";
import { PanelHeader, SidePanel } from "@/components/shell/side-panel";
import { getEvalQuestion, type EvalQuestionDetail, type EvalResult, type EvalRun } from "@/lib/api";
import { AnswerLabel, QuotesLabel, RankLabel } from "./outcome";

export interface Selection {
  run: EvalRun;
  result: EvalResult;
}

interface Props {
  selection: Selection | null;
  onClose: () => void;
  /** Gives focus back to the control that opened the panel. */
  onReturnFocus: () => void;
}

export function QuestionPanel({ selection, onClose, onReturnFocus }: Props) {
  return (
    <SidePanel
      value={selection}
      keyOf={({ run, result }) => `${run.runId}:${result.questionId}`}
      onClose={onClose}
      onReturnFocus={onReturnFocus}
    >
      {(shown) => <PanelBody selection={shown} />}
    </SidePanel>
  );
}

function PanelBody({ selection: { run, result } }: { selection: Selection }) {
  const [detail, setDetail] = useState<EvalQuestionDetail | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let current = true;
    getEvalQuestion(run.runId, result.questionId).then(
      (loaded) => current && setDetail(loaded),
      () => current && setFailed(true),
    );
    return () => {
      current = false;
    };
  }, [run.runId, result.questionId]);

  return (
    <>
      <PanelHeader title={result.question} closeLabel="Close question details">
        <Dialog.Description className="mt-0.5 flex flex-wrap gap-x-3 font-mono text-meta text-ink-muted">
          <span>{result.type}</span>
          <span>{result.expectedDocument ? `expects ${result.expectedDocument}` : "no document covers it"}</span>
        </Dialog.Description>
        <p className="mt-2 flex flex-wrap items-center gap-x-4 text-ui">
          <AnswerLabel result={result} />
          {result.quotesVerified !== null && (
            <span className="inline-flex items-center gap-1.5">
              Quotes: <QuotesLabel result={result} />
            </span>
          )}
        </p>
      </PanelHeader>

      <div className="min-h-0 flex-1 overflow-y-auto overscroll-contain bg-canvas p-4">
        {failed ? (
          <p className="px-1 text-ui">The details could not be loaded. Close this and try again.</p>
        ) : detail ? (
          <Detail detail={detail} model={run.model} />
        ) : (
          <p className="px-1 text-ui text-ink-muted" role="status">
            Loading the details
          </p>
        )}
      </div>
    </>
  );
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section aria-label={title} className="mt-6 first:mt-0">
      <h3 className="px-1 text-ui font-semibold">{title}</h3>
      <div className="mt-2 rounded-sm border border-line bg-surface px-5 py-4">{children}</div>
    </section>
  );
}

function Detail({ detail, model }: { detail: EvalQuestionDetail; model: string }) {
  const facts: [label: string, value: React.ReactNode][] = [
    ["Model", model],
    ["Retrieved at rank", <RankLabel key="rank" result={detail} />],
    ["Cost", cost(detail.trace)],
    ["Time", seconds(detail.trace)],
  ];

  return (
    <>
      <Section title="Expected answer">
        <p className="font-serif text-quote">{detail.expectedAnswer}</p>
      </Section>

      <Section title="Actual answer">
        <p className="font-serif text-quote">{detail.actualAnswer ?? "I don’t know."}</p>
        {detail.quotes.length > 0 && (
          <ul className="mt-4 space-y-3 border-t border-line pt-4">
            {detail.quotes.map((quote, index) => (
              <li key={index} className={quote.verified ? "" : "border-l-2 border-danger pl-3"}>
                <p className="font-mono text-meta text-ink-muted">{quote.documentTitle}</p>
                <blockquote className="mt-1 font-serif text-quote">
                  {quote.verified ? (
                    <mark className="box-decoration-clone rounded-sm bg-highlight py-0.5 text-ink">{quote.quote}</mark>
                  ) : (
                    `“${quote.quote}”`
                  )}
                </blockquote>
                {!quote.verified && (
                  <p className="mt-1 text-ui text-danger">Not word for word in the source, so it was rejected.</p>
                )}
              </li>
            ))}
          </ul>
        )}
      </Section>

      <Section title="Judge’s reason">
        <p className="text-ui">{detail.judgeReason}</p>
      </Section>

      <Section title="Retrieved passages">
        <ol>
          {detail.retrieved.map((chunk) => (
            <li key={chunk.chunkId} className="border-b border-line py-3 first:pt-0 last:border-b-0 last:pb-0">
              <p className="flex flex-wrap items-baseline gap-x-3 text-ui">
                <span className="font-mono text-meta">rank {chunk.rank}</span>
                <span className="font-medium">{chunk.documentTitle}</span>
                <span className="font-mono text-meta text-ink-muted">{location(chunk)}</span>
              </p>
              {(chunk.expected || chunk.cited) && (
                <p className="mt-1 flex flex-wrap gap-x-2 gap-y-1 text-meta font-medium">
                  {chunk.expected && <span className="rounded-sm bg-accent-wash px-1.5">Expected passage</span>}
                  {chunk.cited && <span className="rounded-sm bg-highlight px-1.5">Quoted</span>}
                </p>
              )}
              <p className="mt-1.5 font-serif text-quote text-ink-muted">{chunk.text}</p>
              {chunk.rank > 5 && (
                <p className="mt-1 text-ui text-danger">Below the top 5, so the model did not see it.</p>
              )}
            </li>
          ))}
        </ol>
      </Section>

      <dl className="mt-6 grid grid-cols-[auto_1fr] gap-x-6 gap-y-1 px-1">
        {facts.map(([label, value]) => (
          <div key={label} className="col-span-2 grid grid-cols-subgrid items-baseline">
            <dt className="text-ui text-ink-muted">{label}</dt>
            <dd className="font-mono text-meta">{value}</dd>
          </div>
        ))}
      </dl>
    </>
  );
}
