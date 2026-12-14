"use client";

import { useState } from "react";
import { cost, count, seconds } from "@/components/ask/format";
import { dayMonth, time } from "@/components/documents/format";
import type { Channel, TracePeriod, TraceRecord } from "@/lib/api";
import { CHANNELS, LISTED_CHANNELS, OutcomeLabel, OUTCOMES } from "./labels";

const PAGE = 25;
const CONTROL = "h-9 rounded-md border border-line-strong bg-surface text-ui";

const askedAt = ({ askedAt }: TraceRecord) => `${dayMonth(askedAt)}, ${time(askedAt)}`;

interface Props {
  period: TracePeriod;
  /** Newest first. */
  traces: TraceRecord[];
  openId: string | null;
  onOpen: (trace: TraceRecord, opener: HTMLElement) => void;
}

export function TraceList({ period, traces, openId, onOpen }: Props) {
  const [channel, setChannel] = useState<Channel | "all">("all");
  const [outcome, setOutcome] = useState<TraceRecord["outcome"] | "all">("all");

  const matching = traces
    .filter((trace) => channel === "all" || trace.channel === channel)
    .filter((trace) => outcome === "all" || trace.outcome === outcome);

  // "Show more" counts from the top again when the period or a filter changes.
  const view = `${period} ${channel} ${outcome}`;
  const [paging, setPaging] = useState({ view, limit: PAGE });
  const limit = paging.view === view ? paging.limit : PAGE;
  const shown = matching.slice(0, limit);
  const filtered = channel !== "all" || outcome !== "all";

  return (
    <section aria-labelledby="traces" className="mt-10">
      <div className="flex flex-wrap items-baseline gap-x-3">
        <h2 id="traces" className="text-question font-semibold">
          Questions
        </h2>
        <p role="status" className="font-mono text-meta text-ink-muted">
          {filtered ? `${matching.length} of ${count(traces.length, "question")}` : count(traces.length, "question")}
        </p>
      </div>

      <div className="@container">
        <div className="mt-3 flex flex-wrap gap-2">
          <select
            aria-label="Channel"
            value={channel}
            onChange={(event) => setChannel(event.target.value as Channel | "all")}
            className={`${CONTROL} flex-1 px-2 @md:flex-none`}
          >
            <option value="all">All channels</option>
            {LISTED_CHANNELS.map((value) => (
              <option key={value} value={value}>
                {CHANNELS[value]}
              </option>
            ))}
          </select>
          <select
            aria-label="Outcome"
            value={outcome}
            onChange={(event) => setOutcome(event.target.value as TraceRecord["outcome"] | "all")}
            className={`${CONTROL} flex-1 px-2 @md:flex-none`}
          >
            <option value="all">All outcomes</option>
            {Object.entries(OUTCOMES).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </div>

        {matching.length === 0 ? (
          <div className="mt-3 border-y border-line py-8 text-center">
            <p className="text-body">{filtered ? "No questions match." : "Nothing was asked in this period."}</p>
            {filtered && (
              <button
                type="button"
                onClick={() => {
                  setChannel("all");
                  setOutcome("all");
                }}
                className="mt-3 h-9 rounded-md border border-line-strong px-3 text-ui font-medium hover:bg-accent-wash"
              >
                Clear filters
              </button>
            )}
          </div>
        ) : (
          <>
            <Table traces={shown} openId={openId} onOpen={onOpen} />
            <List traces={shown} openId={openId} onOpen={onOpen} />
            {matching.length > shown.length && (
              <div className="mt-4 flex flex-wrap items-center gap-x-4 gap-y-2">
                <button
                  type="button"
                  onClick={() => setPaging({ view, limit: limit + PAGE })}
                  className="h-9 rounded-md border border-line-strong px-3 text-ui font-medium hover:bg-accent-wash"
                >
                  Show {Math.min(PAGE, matching.length - shown.length)} more
                </button>
                <p className="text-ui text-ink-muted">
                  Showing {shown.length} of {matching.length}
                </p>
              </div>
            )}
          </>
        )}
      </div>
    </section>
  );
}

type RowsProps = Pick<Props, "traces" | "openId" | "onOpen">;

function Table({ traces, openId, onOpen }: RowsProps) {
  return (
    <table className="mt-3 hidden w-full table-fixed border-collapse text-left @2xl:table">
      <thead className="border-b border-line-strong text-meta text-ink-muted">
        <tr>
          <th scope="col" className="w-32 px-2 py-2 font-medium">
            Asked
          </th>
          <th scope="col" className="px-2 font-medium">
            Question
          </th>
          <th scope="col" className="hidden w-24 px-2 font-medium @3xl:table-cell">
            Channel
          </th>
          <th scope="col" className="w-36 px-2 font-medium">
            Outcome
          </th>
          <th scope="col" className="w-24 px-2 text-right font-medium">
            Cost
          </th>
          <th scope="col" className="w-20 px-2 text-right font-medium">
            Time
          </th>
        </tr>
      </thead>
      <tbody>
        {traces.map((trace) => {
          const open = openId === trace.traceId;
          return (
            <tr
              key={trace.traceId}
              // The question button is the keyboard route; the rest of the row is for the mouse.
              onClick={(event) => onOpen(trace, event.currentTarget.querySelector("button")!)}
              className={`cursor-pointer border-b border-line align-top text-ui hover:bg-accent-wash ${open ? "bg-accent-wash" : ""}`}
            >
              <td className="px-2 py-2.5 font-mono text-meta leading-5">{askedAt(trace)}</td>
              <td className="px-2 py-2.5">
                <button
                  type="button"
                  aria-haspopup="dialog"
                  aria-expanded={open}
                  className="rounded-sm text-left font-medium hover:underline"
                >
                  {trace.question}
                </button>
              </td>
              <td className="hidden px-2 py-2.5 @3xl:table-cell">{CHANNELS[trace.channel]}</td>
              <td className="px-2 py-2.5">
                <OutcomeLabel outcome={trace.outcome} />
              </td>
              <td className="px-2 py-2.5 text-right font-mono text-meta leading-5">{cost(trace)}</td>
              <td className="px-2 py-2.5 text-right font-mono text-meta leading-5">{seconds(trace)}</td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}

function List({ traces, openId, onOpen }: RowsProps) {
  return (
    <ul className="mt-3 border-t border-line @2xl:hidden">
      {traces.map((trace) => (
        <li key={trace.traceId} className="border-b border-line">
          <button
            type="button"
            aria-haspopup="dialog"
            aria-expanded={openId === trace.traceId}
            onClick={(event) => onOpen(trace, event.currentTarget)}
            className="block w-full py-3 text-left"
          >
            <span className="block text-ui font-medium">{trace.question}</span>
            <span className="mt-1 block text-ui">
              <OutcomeLabel outcome={trace.outcome} />
            </span>
            <span className="mt-1 flex flex-wrap gap-x-3 font-mono text-meta text-ink-muted">
              <span>{askedAt(trace)}</span>
              <span>{CHANNELS[trace.channel]}</span>
              <span>{cost(trace)}</span>
              <span>{seconds(trace)}</span>
            </span>
          </button>
        </li>
      ))}
    </ul>
  );
}
