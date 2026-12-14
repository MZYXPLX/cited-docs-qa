"use client";

import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { duration, usd } from "@/components/ask/format";
import { date, message } from "@/components/documents/format";
import { useDemoPerson } from "@/components/shell/demo-person";
import { Segmented } from "@/components/shell/segmented";
import { Stat, StatGrid } from "@/components/shell/stats";
import {
  getTraceSummary,
  listTraces,
  usingSampleData,
  type TracePeriod,
  type TraceRecord,
  type TraceStats,
} from "@/lib/api";
import { LatencyChart } from "./latency-chart";
import { TraceList } from "./trace-list";
import { TracePanel } from "./trace-panel";

const PERIODS = [
  { value: "today", label: "Today" },
  { value: "7d", label: "7 days" },
  { value: "30d", label: "30 days" },
] as const;

interface Loaded {
  period: TracePeriod;
  stats: TraceStats;
  traces: TraceRecord[];
}

export function TracesScreen() {
  const { person } = useDemoPerson();
  const [period, setPeriod] = useState<TracePeriod>("7d");
  const [loaded, setLoaded] = useState<Loaded | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);
  const [open, setOpen] = useState<TraceRecord | null>(null);
  const opener = useRef<HTMLElement | null>(null);

  useEffect(() => {
    let current = true;
    Promise.all([getTraceSummary(period), listTraces(period)]).then(
      ([stats, traces]) => {
        if (!current) return;
        setLoaded({ period, stats, traces });
        setLoadError(null);
      },
      (error) => current && setLoadError(message(error)),
    );
    return () => {
      current = false;
    };
  }, [period, attempt]);

  // Next keeps this page's state when you leave it, so close the panel on the way out.
  useLayoutEffect(() => () => setOpen(null), []);

  const stats = loaded?.stats;
  const newest = loaded?.traces[0];

  return (
    <div className={`transition-[padding] duration-200 ${open ? "lg:pr-panel" : ""}`}>
      <main className="@container mx-auto max-w-board px-4 pt-8 pb-20 md:px-6 md:pt-14">
        <h1 className="font-serif text-display md:text-display-lg">Traces</h1>
        <p className="mt-3 text-body text-ink-muted">What every question cost and how long it took.</p>
        {person && !person.isAdmin && (
          <p className="mt-2 text-ui text-ink-muted">
            Only your own questions, as {person.name}. The administrator sees everyone&rsquo;s.
          </p>
        )}
        {usingSampleData && (
          <p className="mt-2 text-ui text-ink-muted">
            Sample data: these questions and timings are invented
            {newest ? `, up to ${date(newest.askedAt)}` : ""}.
          </p>
        )}

        <div className="mt-6">
          <Segmented label="Period" name="period" options={PERIODS} value={period} onChange={setPeriod} />
        </div>

        {loadError && (
          <div className="mt-10">
            <p className="text-body">The traces could not be loaded. {loadError}</p>
            <button
              type="button"
              onClick={() => {
                setLoadError(null);
                setAttempt((n) => n + 1);
              }}
              className="mt-3 h-9 rounded-md border border-line-strong px-3 text-ui font-medium hover:bg-accent-wash"
            >
              Try again
            </button>
          </div>
        )}

        {loaded && stats ? (
          // The last period stays in place, faded, while another loads.
          <div className={loaded.period === period ? "" : "opacity-60"}>
            <section aria-label="Summary">
              <StatGrid className="mt-6 grid-cols-2 @3xl:grid-cols-5">
                <Stat label="p50 latency" value={stats.p50Ms === null ? "n/a" : duration(stats.p50Ms)}>
                  <dd className="mt-2 text-ui text-ink-muted">Half of the replies were this fast or faster.</dd>
                </Stat>
                <Stat label="p95 latency" value={stats.p95Ms === null ? "n/a" : duration(stats.p95Ms)}>
                  <dd className="mt-2 text-ui text-ink-muted">19 in 20 were this fast or faster.</dd>
                </Stat>
                <Stat
                  label="Average cost"
                  value={stats.averageCostUsd === null ? "n/a" : usd(stats.averageCostUsd)}
                >
                  <dd className="mt-2 text-ui text-ink-muted">For one question.</dd>
                </Stat>
                <Stat label="Total cost" value={usd(stats.totalCostUsd)}>
                  <dd className="mt-2 text-ui text-ink-muted">For the whole period.</dd>
                </Stat>
                <Stat
                  label="Questions"
                  value={stats.questions.toLocaleString("en-GB")}
                  className="col-span-2 @3xl:col-span-1"
                >
                  <dd className="mt-2 text-ui text-ink-muted">Evaluation runs are not counted.</dd>
                </Stat>
              </StatGrid>
            </section>

            <LatencyChart stats={stats} />

            <TraceList
              period={loaded.period}
              traces={loaded.traces}
              openId={open?.traceId ?? null}
              onOpen={(trace, from) => {
                opener.current = from;
                setOpen(trace);
              }}
            />
          </div>
        ) : (
          !loadError && (
            <p role="status" className="mt-10 text-ui text-ink-muted">
              Loading the traces
            </p>
          )
        )}
      </main>

      <TracePanel trace={open} onClose={() => setOpen(null)} onReturnFocus={() => opener.current?.focus()} />
    </div>
  );
}
