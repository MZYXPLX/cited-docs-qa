// Thirty days of invented questions. The generator is seeded, so every reload
// shows the same history, ending at a fixed moment.
import type { Channel, LatencyBucket, TraceDetail, TracePeriod, TraceRecord, TraceStats } from "../types";
import { QUESTIONS, type EvalQuestion } from "./evals";
import { anyChunk } from "./library";
import { stageDetails, tokens, traceSummary } from "./models";

/** Where the sample history stops: a Monday afternoon. */
const NOW = new Date(2026, 11, 14, 17, 0);
/** Days ago on which the model provider was slow. */
const SLOW_DAY = 17;
const DAYS: Record<TracePeriod, number> = { today: 1, "7d": 7, "30d": 30 };

/** A small seeded random number generator (mulberry32). */
function seeded(seed: number) {
  return () => {
    seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** Midnight at the start of the day that many days before "now". */
const day = (daysAgo: number) => new Date(NOW.getFullYear(), NOW.getMonth(), NOW.getDate() - daysAgo);

const at = (date: Date, hours: number, minutes = 0) =>
  new Date(date.getFullYear(), date.getMonth(), date.getDate(), hours, minutes);

function generate(): TraceDetail[] {
  const random = seeded(14);
  const between = (low: number, high: number) => Math.round(low + random() * (high - low));
  const pick = <T>(list: T[]) => list[Math.floor(random() * list.length)];
  const answerable = QUESTIONS.filter((question) => question.expected);
  const unanswerable = QUESTIONS.filter((question) => !question.expected);

  function trace(askedAt: Date, slow: boolean, number: number): TraceDetail {
    const spec: EvalQuestion = random() < 0.82 ? pick(answerable) : pick(unanswerable);
    const answered = spec.expected !== null && random() > 0.06;
    const channel: Channel = random() < 0.42 ? "slack" : "web";
    const usage = tokens(between(8, 22), between(1500, 2500), answered ? between(90, 200) : between(30, 55));
    // Now and then the model takes far longer than usual, which is what p95 is for.
    const tail = random() < 0.07 ? between(900, 2200) : 0;
    const generate = (answered ? between(620, 1250) : between(380, 700)) + tail;
    const latencyMs = {
      embed: between(60, 130),
      retrieve: between(28, 65),
      generate: slow ? Math.round(generate * 2.3) : generate,
      check: answered ? between(12, 32) : 0,
    };

    const ids = spec.others.slice(0, 5);
    const cited = answered ? spec.expected : null;
    if (cited) ids.splice(random() < 0.7 ? 0 : between(1, 2), 0, cited);

    return {
      traceId: `tr-${String(number).padStart(4, "0")}`,
      askedAt: askedAt.toISOString(),
      question: spec.question,
      channel,
      outcome: answered ? "answered" : "unknown",
      ...traceSummary(usage, latencyMs),
      stages: stageDetails(usage),
      retrieved: ids.slice(0, 5).map((id, index) => {
        const { chunkId, documentTitle, page, heading } = anyChunk(id);
        return { rank: index + 1, chunkId, documentTitle, page, heading, cited: id === cited };
      }),
    };
  }

  const traces: TraceDetail[] = [];
  for (let daysAgo = DAYS["30d"] - 1; daysAgo >= 0; daysAgo -= 1) {
    const date = day(daysAgo);
    const weekend = date.getDay() === 0 || date.getDay() === 6;
    const questions = daysAgo === 0 ? 34 : weekend ? between(3, 6) : between(14, 26);
    // Questions arrive between 07:00 and 19:00, and today only up to "now".
    const close = (daysAgo === 0 ? NOW.getHours() : 19) * 60;
    const minutes = Array.from({ length: questions }, () => between(7 * 60, close - 1)).sort((a, b) => a - b);
    for (const minute of minutes) {
      traces.push(trace(at(date, 0, minute), daysAgo === SLOW_DAY, traces.length + 1));
    }
  }
  return traces.reverse();
}

/** Newest first. Built on first use. */
let history: TraceDetail[] | null = null;
const all = () => (history ??= generate());

const within = (period: TracePeriod) => {
  const from = day(DAYS[period] - 1).getTime();
  return all().filter((trace) => Date.parse(trace.askedAt) >= from);
};

const total = ({ latencyMs }: TraceRecord) =>
  latencyMs.embed + latencyMs.retrieve + latencyMs.generate + latencyMs.check;

/** Nearest rank: the value that the given share of questions came in at or under. */
function percentile(traces: TraceRecord[], share: number) {
  if (traces.length === 0) return null;
  const sorted = traces.map(total).sort((a, b) => a - b);
  return sorted[Math.ceil(share * sorted.length) - 1];
}

export function tracesIn(period: TracePeriod): TraceRecord[] {
  return within(period).map(({ traceId, askedAt, question, channel, outcome, costUsd, latencyMs }) => ({
    traceId,
    askedAt,
    question,
    channel,
    outcome,
    costUsd,
    latencyMs,
  }));
}

export function traceStats(period: TracePeriod): TraceStats {
  const traces = within(period);
  const bucket = period === "today" ? "hour" : "day";
  const starts =
    bucket === "hour"
      ? Array.from({ length: NOW.getHours() - 7 }, (_, index) => at(NOW, 7 + index))
      : Array.from({ length: DAYS[period] }, (_, index) => day(DAYS[period] - 1 - index));

  const latency: LatencyBucket[] = starts.map((start, index) => {
    const end = starts[index + 1]?.getTime() ?? Number.MAX_SAFE_INTEGER;
    const inside = traces.filter((trace) => {
      const time = Date.parse(trace.askedAt);
      return time >= start.getTime() && time < end;
    });
    return {
      start: start.toISOString(),
      questions: inside.length,
      p50Ms: percentile(inside, 0.5),
      p95Ms: percentile(inside, 0.95),
    };
  });

  const totalCostUsd = traces.reduce((sum, trace) => sum + trace.costUsd, 0);
  return {
    questions: traces.length,
    p50Ms: percentile(traces, 0.5),
    p95Ms: percentile(traces, 0.95),
    averageCostUsd: traces.length ? totalCostUsd / traces.length : null,
    totalCostUsd,
    bucket,
    latency,
  };
}

export function findTrace(traceId: string): TraceDetail {
  const trace = all().find((other) => other.traceId === traceId);
  if (!trace) throw new Error(`No trace with id ${traceId}.`);
  return structuredClone(trace);
}
