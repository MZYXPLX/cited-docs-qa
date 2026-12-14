"use client";

import { count, usd } from "@/components/ask/format";
import { date } from "@/components/documents/format";
import type { EvalRun } from "@/lib/api";

interface Props {
  runs: EvalRun[];
  selected: EvalRun;
  onSelect: (runId: string) => void;
}

/** Every run, newest first. The list is also how you pick which one to read. */
export function RunHistory({ runs, selected, onSelect }: Props) {
  const facts: [label: string, value: string][] = [
    ["Commit", selected.commit],
    ["Changed", selected.change],
    ["Model", selected.model],
    ["Questions", String(selected.questionCount)],
    ["Cost of run", usd(selected.costUsd)],
  ];

  return (
    <section aria-labelledby="runs" className="mt-10">
      <div className="flex flex-wrap items-baseline gap-x-3">
        <h2 id="runs" className="text-question font-semibold">
          Runs
        </h2>
        <p className="font-mono text-meta text-ink-muted">{count(runs.length, "run")}, newest first</p>
      </div>

      <div className="mt-3 @2xl:hidden">
        <select
          aria-label="Run"
          value={selected.runId}
          onChange={(event) => onSelect(event.target.value)}
          className="h-9 w-full rounded-md border border-line-strong bg-surface px-2 text-ui"
        >
          {runs.map((run) => (
            <option key={run.runId} value={run.runId}>
              {date(run.startedAt)}, {run.commit}
            </option>
          ))}
        </select>
        <dl className="mt-3 grid grid-cols-[auto_1fr] gap-x-6 gap-y-1">
          {facts.map(([label, value]) => (
            <div key={label} className="col-span-2 grid grid-cols-subgrid items-baseline">
              <dt className="text-ui text-ink-muted">{label}</dt>
              <dd className={label === "Changed" ? "text-ui" : "font-mono text-meta"}>{value}</dd>
            </div>
          ))}
        </dl>
      </div>

      <table className="mt-3 hidden w-full table-fixed border-collapse text-left @2xl:table">
        <thead className="border-b border-line-strong text-meta text-ink-muted">
          <tr>
            <th scope="col" className="w-40 px-2 py-2 font-medium">
              Date
            </th>
            <th scope="col" className="w-24 px-2 font-medium">
              Commit
            </th>
            <th scope="col" className="px-2 font-medium">
              What changed
            </th>
            <th scope="col" className="hidden w-48 px-2 font-medium @4xl:table-cell">
              Model
            </th>
            <th scope="col" className="hidden w-24 px-2 text-right font-medium @3xl:table-cell">
              Questions
            </th>
            <th scope="col" className="w-24 px-2 text-right font-medium">
              Cost
            </th>
          </tr>
        </thead>
        <tbody>
          {runs.map((run) => {
            const current = run.runId === selected.runId;
            return (
              <tr
                key={run.runId}
                onClick={() => onSelect(run.runId)}
                className={`cursor-pointer border-b border-line align-top hover:bg-accent-wash ${current ? "bg-accent-wash" : ""}`}
              >
                <td className="px-2 py-2.5">
                  <label className="flex cursor-pointer items-center gap-2.5 text-ui font-medium">
                    <input
                      type="radio"
                      name="run"
                      checked={current}
                      onChange={() => onSelect(run.runId)}
                      className="size-4 accent-accent"
                    />
                    {date(run.startedAt)}
                  </label>
                </td>
                <td className="px-2 py-2.5 font-mono text-meta leading-5">{run.commit}</td>
                <td className="px-2 py-2.5 text-ui">{run.change}</td>
                <td className="hidden px-2 py-2.5 font-mono text-meta leading-5 @4xl:table-cell">{run.model}</td>
                <td className="hidden px-2 py-2.5 text-right font-mono text-meta leading-5 @3xl:table-cell">
                  {run.questionCount}
                </td>
                <td className="px-2 py-2.5 text-right font-mono text-meta leading-5">{usd(run.costUsd)}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </section>
  );
}
