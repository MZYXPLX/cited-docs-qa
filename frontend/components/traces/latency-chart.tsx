"use client";

import { useEffect, useRef, useState } from "react";
import { count, duration } from "@/components/ask/format";
import { dayMonth, time } from "@/components/documents/format";
import type { LatencyBucket, TraceStats } from "@/lib/api";

const HEIGHT = 220;
const EDGE = { top: 12, right: 36, bottom: 26, left: 52 }; // room for "0.25 s"
const PLOT_HEIGHT = HEIGHT - EDGE.top - EDGE.bottom;
const TOOLTIP_WIDTH = 160;

/** p95 is drawn first so the p50 line sits on top where they meet. */
const SERIES = [
  { key: "p95Ms", name: "p95", stroke: "var(--chart-second)", swatch: "bg-chart-second" },
  { key: "p50Ms", name: "p50", stroke: "var(--accent)", swatch: "bg-accent" },
] as const;

type Key = (typeof SERIES)[number]["key"];

/** Round steps for the scale, in milliseconds, with about four gridlines. */
function scale(highest: number) {
  const step = [250, 500, 1000, 2000, 2500, 5000, 10_000].find((size) => highest / size <= 4) ?? 20_000;
  const top = Math.max(1, Math.ceil(highest / step)) * step;
  return { top, ticks: Array.from({ length: top / step + 1 }, (_, index) => index * step) };
}

const when = ({ start }: LatencyBucket, bucket: TraceStats["bucket"]) =>
  bucket === "hour" ? time(start) : dayMonth(start);

export function LatencyChart({ stats }: { stats: TraceStats }) {
  const { latency, bucket } = stats;
  const frame = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(0);
  const [picked, setPicked] = useState<number | null>(null);
  const [asTable, setAsTable] = useState(false);

  useEffect(() => {
    const element = frame.current;
    if (!element) return;
    const observer = new ResizeObserver(([entry]) => setWidth(entry.contentRect.width));
    observer.observe(element);
    return () => observer.disconnect();
  }, []);

  // A shorter period may have fewer points than the one picked before.
  const active = picked !== null && picked < latency.length ? picked : null;
  const plotWidth = Math.max(0, width - EDGE.left - EDGE.right);
  const step = latency.length > 1 ? plotWidth / (latency.length - 1) : 0;
  const x = (index: number) => EDGE.left + (latency.length > 1 ? index * step : plotWidth / 2);
  const { top, ticks } = scale(Math.max(0, ...latency.map((point) => point.p95Ms ?? 0)));
  const y = (ms: number) => EDGE.top + PLOT_HEIGHT - (ms / top) * PLOT_HEIGHT;

  /** Breaks the line where nothing was asked. */
  const path = (key: Key) =>
    latency
      .map((point, index) => {
        const value = point[key];
        if (value === null) return "";
        const joined = index > 0 && latency[index - 1][key] !== null;
        return `${joined ? "L" : "M"}${x(index).toFixed(1)} ${y(value).toFixed(1)}`;
      })
      .join("");

  // Every point gets a dot when there are few; otherwise only the ones that need it.
  const dotted = (index: number, key: Key) =>
    latency.length <= 12 ||
    index === active ||
    index === latency.length - 1 ||
    (latency[index - 1]?.[key] == null && latency[index + 1]?.[key] == null);

  // Date labels are counted back from the newest, far enough apart not to collide.
  const every = Math.max(1, Math.ceil(latency.length / Math.max(1, Math.floor(plotWidth / 56))));

  const last = [...latency].reverse().find((point) => point.p95Ms !== null);
  const lastIndex = last ? latency.indexOf(last) : 0;
  // Names at the ends of the lines, pushed apart when the ends nearly touch.
  const close = last ? y(last.p50Ms!) - y(last.p95Ms!) < 14 : false;

  const point = active === null ? null : latency[active];
  const readout = point
    ? `${when(point, bucket)}: ${
        point.p50Ms === null
          ? point.questions === 0
            ? "no questions"
            : `no replies to ${count(point.questions, "question")}`
          : `p50 ${duration(point.p50Ms)}, p95 ${duration(point.p95Ms!)}, ${count(point.questions, "question")}`
      }`
    : "";

  function move(event: React.KeyboardEvent) {
    const end = latency.length - 1;
    const from = active ?? end;
    const to = {
      ArrowLeft: Math.max(0, from - 1),
      ArrowRight: Math.min(end, from + 1),
      Home: 0,
      End: end,
    }[event.key];
    if (to !== undefined) {
      event.preventDefault();
      setPicked(to);
    } else if (event.key === "Escape") setPicked(null);
  }

  function follow(event: React.PointerEvent<SVGSVGElement>) {
    const offset = event.clientX - event.currentTarget.getBoundingClientRect().left - EDGE.left;
    setPicked(Math.min(latency.length - 1, Math.max(0, Math.round(offset / (step || 1)))));
  }

  return (
    <section aria-labelledby="latency" className="mt-10">
      <div className="flex flex-wrap items-center gap-x-5 gap-y-1">
        <h2 id="latency" className="text-question font-semibold">
          Latency over time
        </h2>
        <ul className="flex gap-4 font-mono text-meta" aria-label="Lines">
          {[...SERIES].reverse().map((series) => (
            <li key={series.name} className="flex items-center gap-1.5">
              <span aria-hidden className={`h-0.5 w-4 ${series.swatch}`} />
              {series.name}
            </li>
          ))}
        </ul>
        <button
          type="button"
          onClick={() => setAsTable(!asTable)}
          className="ml-auto rounded-sm py-1 text-ui text-accent hover:underline"
        >
          {asTable ? "Show the chart" : "Show as a table"}
        </button>
      </div>

      <div className="mt-3 rounded-md border border-line bg-surface p-3">
        <div ref={frame} className={`relative ${asTable ? "hidden" : ""}`}>
          <div
            tabIndex={0}
            role="group"
            aria-label={`Latency by ${bucket}. Use the left and right arrow keys to read each ${bucket}.`}
            onKeyDown={move}
            onFocus={() => setPicked((current) => current ?? latency.length - 1)}
            onBlur={() => setPicked(null)}
            className="rounded-sm"
            style={{ height: HEIGHT }}
          >
            {width > 0 && (
              <svg
                aria-hidden
                width={width}
                height={HEIGHT}
                onPointerMove={follow}
                onPointerDown={follow}
                onPointerLeave={() => setPicked(null)}
                className="block touch-pan-y fill-ink-muted font-mono text-meta"
              >
                {ticks.map((tick) => (
                  <g key={tick}>
                    <line
                      x1={EDGE.left}
                      x2={width - EDGE.right}
                      y1={y(tick)}
                      y2={y(tick)}
                      stroke={tick === 0 ? "var(--line-strong)" : "var(--line)"}
                    />
                    <text x={EDGE.left - 8} y={y(tick) + 4} textAnchor="end">
                      {tick === 0 ? "0" : `${tick / 1000} s`}
                    </text>
                  </g>
                ))}

                {latency.map((item, index) =>
                  (latency.length - 1 - index) % every === 0 ? (
                    <text key={item.start} x={x(index)} y={HEIGHT - 6} textAnchor="middle">
                      {when(item, bucket)}
                    </text>
                  ) : null,
                )}

                {active !== null && (
                  <line x1={x(active)} x2={x(active)} y1={EDGE.top} y2={y(0)} stroke="var(--line-strong)" />
                )}

                {SERIES.map((series) => (
                  <g key={series.name}>
                    <path
                      d={path(series.key)}
                      fill="none"
                      stroke={series.stroke}
                      strokeWidth="2"
                      strokeLinecap="round"
                      strokeLinejoin="round"
                    />
                    {latency.map((item, index) => {
                      const value = item[series.key];
                      return value !== null && dotted(index, series.key) ? (
                        <circle
                          key={item.start}
                          cx={x(index)}
                          cy={y(value)}
                          r="4"
                          fill={series.stroke}
                          stroke="var(--surface)"
                          strokeWidth="2"
                        />
                      ) : null;
                    })}
                    {last && (
                      <text
                        x={x(lastIndex) + 9}
                        y={y(last[series.key]!) + 4 + (close ? (series.key === "p95Ms" ? -6 : 6) : 0)}
                        className="fill-ink"
                      >
                        {series.name}
                      </text>
                    )}
                  </g>
                ))}
              </svg>
            )}
          </div>

          {point && (
            <div
              aria-hidden
              className="pointer-events-none absolute top-1 rounded-md border border-line bg-surface px-3 py-2 shadow-lg"
              style={{
                width: TOOLTIP_WIDTH,
                // Beside the crosshair, on whichever side has room.
                left:
                  x(active!) + 12 + TOOLTIP_WIDTH > width
                    ? Math.max(0, x(active!) - 12 - TOOLTIP_WIDTH)
                    : x(active!) + 12,
              }}
            >
              <p className="font-mono text-meta text-ink-muted">{when(point, bucket)}</p>
              {[...SERIES].reverse().map((series) => (
                <p key={series.name} className="flex items-center gap-2">
                  <span className={`h-0.5 w-3 ${series.swatch}`} />
                  <span className="text-ui font-semibold">
                    {point[series.key] === null ? "none" : duration(point[series.key]!)}
                  </span>
                  <span className="text-ui text-ink-muted">{series.name}</span>
                </p>
              ))}
              <p className="text-ui text-ink-muted">{count(point.questions, "question")}</p>
            </div>
          )}
          <p role="status" className="sr-only">
            {readout}
          </p>
        </div>

        {asTable && (
          <div
            tabIndex={0}
            role="region"
            aria-label="Latency table"
            className="max-h-64 overflow-y-auto rounded-sm"
          >
            <table className="w-full border-collapse text-left font-mono text-meta">
              <thead className="sticky top-0 bg-surface text-ink-muted">
                <tr className="border-b border-line-strong">
                  <th scope="col" className="py-2 font-medium">
                    {bucket === "hour" ? "Hour" : "Day"}
                  </th>
                  <th scope="col" className="py-2 text-right font-medium">
                    Questions
                  </th>
                  <th scope="col" className="py-2 text-right font-medium">
                    p50
                  </th>
                  <th scope="col" className="py-2 text-right font-medium">
                    p95
                  </th>
                </tr>
              </thead>
              <tbody>
                {latency.map((item) => (
                  <tr key={item.start} className="border-b border-line last:border-b-0">
                    <th scope="row" className="py-1.5 font-normal">
                      {when(item, bucket)}
                    </th>
                    <td className="py-1.5 text-right">{item.questions}</td>
                    <td className="py-1.5 text-right">{item.p50Ms === null ? "none" : duration(item.p50Ms)}</td>
                    <td className="py-1.5 text-right">{item.p95Ms === null ? "none" : duration(item.p95Ms)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </section>
  );
}
