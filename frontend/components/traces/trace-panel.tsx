"use client";

import { Dialog } from "radix-ui";
import { useEffect, useState } from "react";
import { cost, duration, location, seconds, totalMs, usd } from "@/components/ask/format";
import { dateTime } from "@/components/documents/format";
import { PanelHeader, SidePanel } from "@/components/shell/side-panel";
import { getTrace, type Stage, type TraceDetail, type TraceRecord } from "@/lib/api";
import { ASKED, OutcomeLabel } from "./labels";

const STAGES: Record<Stage, string> = { embed: "Embed", retrieve: "Retrieve", generate: "Generate", check: "Check" };

interface Props {
  trace: TraceRecord | null;
  onClose: () => void;
  /** Gives focus back to the control that opened the panel. */
  onReturnFocus: () => void;
}

export function TracePanel({ trace, onClose, onReturnFocus }: Props) {
  return (
    <SidePanel value={trace} keyOf={({ traceId }) => traceId} onClose={onClose} onReturnFocus={onReturnFocus}>
      {(shown) => <PanelBody trace={shown} />}
    </SidePanel>
  );
}

function PanelBody({ trace }: { trace: TraceRecord }) {
  const [detail, setDetail] = useState<TraceDetail | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let current = true;
    getTrace(trace.traceId).then(
      (loaded) => current && setDetail(loaded),
      () => current && setFailed(true),
    );
    return () => {
      current = false;
    };
  }, [trace.traceId]);

  return (
    <>
      <PanelHeader title={trace.question} closeLabel="Close trace">
        <Dialog.Description className="mt-0.5 flex flex-wrap gap-x-3 font-mono text-meta text-ink-muted">
          <span>{dateTime(trace.askedAt)}</span>
          <span>{ASKED[trace.channel]}</span>
        </Dialog.Description>
        <p className="mt-2 text-ui">
          <OutcomeLabel outcome={trace.outcome} />
        </p>
      </PanelHeader>

      <div className="min-h-0 flex-1 overflow-y-auto overscroll-contain bg-canvas p-4">
        {failed ? (
          <p className="px-1 text-ui">The trace could not be loaded. Close this and try again.</p>
        ) : detail ? (
          <Detail detail={detail} />
        ) : (
          <p className="px-1 text-ui text-ink-muted" role="status">
            Loading the trace
          </p>
        )}
      </div>
    </>
  );
}

function Detail({ detail }: { detail: TraceDetail }) {
  const total = totalMs(detail);
  const sum = (key: "tokensIn" | "tokensOut") =>
    detail.stages.reduce((tokens, stage) => tokens + (stage[key] ?? 0), 0).toLocaleString("en-GB");

  const facts: [label: string, value: string][] = [
    ["Total time", seconds(detail)],
    ["Total cost", cost(detail)],
    ["Tokens in", sum("tokensIn")],
    ["Tokens out", sum("tokensOut")],
  ];

  return (
    <>
      <dl className="grid grid-cols-[auto_1fr] gap-x-6 gap-y-1 px-1">
        {facts.map(([label, value]) => (
          <div key={label} className="col-span-2 grid grid-cols-subgrid items-baseline">
            <dt className="text-ui text-ink-muted">{label}</dt>
            <dd className="font-mono text-meta">{value}</dd>
          </div>
        ))}
      </dl>

      <section aria-label="Stages" className="mt-6">
        <h3 className="px-1 text-ui font-semibold">Stages</h3>
        <ol className="mt-2 rounded-sm border border-line bg-surface px-4">
          {detail.stages.map((stage, index) => {
            const ms = detail.latencyMs[stage.stage];
            // Each stage starts where the one before it stopped.
            const start = detail.stages.slice(0, index).reduce((time, before) => time + detail.latencyMs[before.stage], 0);
            return (
              <li key={stage.stage} className="border-b border-line py-3 last:border-b-0">
                <div className="grid grid-cols-[4.5rem_minmax(0,1fr)_4.5rem] items-center gap-x-3">
                  <span className="text-ui font-medium">{STAGES[stage.stage]}</span>
                  <span aria-hidden className="relative h-3">
                    <span className="absolute inset-x-0 top-1.5 h-px bg-line" />
                    {ms > 0 && (
                      <span
                        className="absolute inset-y-0 rounded-sm bg-accent"
                        style={{ left: `${(start / total) * 100}%`, width: `max(2px, ${(ms / total) * 100}%)` }}
                      />
                    )}
                  </span>
                  <span className="text-right font-mono text-meta">{ms > 0 ? duration(ms) : "not run"}</span>
                </div>
                {ms > 0 && (
                  <p className="mt-1.5 flex flex-wrap gap-x-3 font-mono text-meta text-ink-muted">
                    <span>{stage.model ?? "no model"}</span>
                    {stage.tokensIn !== null && <span>{stage.tokensIn.toLocaleString("en-GB")} in</span>}
                    {stage.tokensOut !== null && <span>{stage.tokensOut.toLocaleString("en-GB")} out</span>}
                    <span>{usd(stage.costUsd)}</span>
                  </p>
                )}
              </li>
            );
          })}
        </ol>
      </section>

      <section aria-label="Retrieved passages" className="mt-6">
        <h3 className="px-1 text-ui font-semibold">Retrieved passages</h3>
        {detail.retrieved.length === 0 && <p className="mt-2 px-1 text-ui text-ink-muted">Nothing was retrieved.</p>}
        <ol className="mt-2 rounded-sm border border-line bg-surface px-4 empty:hidden">
          {detail.retrieved.map((chunk) => (
            <li key={chunk.chunkId} className="flex gap-3 border-b border-line py-2.5 last:border-b-0">
              <span className="w-4 shrink-0 pt-px font-mono text-meta text-ink-muted">{chunk.rank}</span>
              <div className="min-w-0 flex-1">
                <p className="flex flex-wrap items-center justify-between gap-x-3">
                  <span className="font-mono text-meta break-all">{chunk.chunkId}</span>
                  {chunk.cited && <span className="rounded-sm bg-highlight px-1.5 text-meta font-medium">Quoted</span>}
                </p>
                <p className="mt-0.5 flex flex-wrap gap-x-3 text-ui text-ink-muted">
                  <span>{chunk.documentTitle}</span>
                  <span>{location(chunk)}</span>
                </p>
              </div>
            </li>
          ))}
        </ol>
      </section>
    </>
  );
}
