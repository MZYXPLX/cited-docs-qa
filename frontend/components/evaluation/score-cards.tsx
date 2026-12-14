import { ArrowDown, ArrowUp, Minus } from "lucide-react";
import { date } from "@/components/documents/format";
import { Stat, StatGrid } from "@/components/shell/stats";
import type { EvalRun, EvalScores, Share } from "@/lib/api";

const ratio = ({ hits, of }: Share) => (of === 0 ? null : hits / of);

interface Metric {
  label: string;
  /** 0 to 1, or null when there was nothing to measure. */
  value: (scores: EvalScores) => number | null;
  unit: "percent" | "score";
  meaning: (scores: EvalScores) => string;
}

const METRICS: Metric[] = [
  {
    label: "Retrieval recall@5",
    value: (scores) => ratio(scores.recallAt5),
    unit: "percent",
    meaning: ({ recallAt5: { hits, of } }) => `The right passage was in the top 5 for ${hits} of ${of} questions.`,
  },
  {
    label: "Mean reciprocal rank",
    value: (scores) => scores.mrr,
    unit: "score",
    meaning: () => "How high the right passage ranked. 1.00 means always first.",
  },
  {
    label: "Answer accuracy",
    value: (scores) => ratio(scores.answerAccuracy),
    unit: "percent",
    meaning: ({ answerAccuracy: { hits, of } }) => `The judge marked ${hits} of ${of} answerable questions correct.`,
  },
  {
    label: "Citation match",
    value: (scores) => ratio(scores.citationMatch),
    unit: "percent",
    meaning: ({ citationMatch: { hits, of } }) => `${hits} of ${of} answers quoted their sources word for word.`,
  },
  {
    label: "Refusal precision",
    value: (scores) => ratio(scores.refusalPrecision),
    unit: "percent",
    meaning: ({ refusalPrecision: { hits, of } }) => `${hits} of ${of} “I don’t know” replies were right to say it.`,
  },
  {
    label: "Refusal recall",
    value: (scores) => ratio(scores.refusalRecall),
    unit: "percent",
    meaning: ({ refusalRecall: { hits, of } }) => `${hits} of ${of} questions with no answer got “I don’t know”.`,
  },
];

export function ScoreCards({ run, previous }: { run: EvalRun; previous: EvalRun | null }) {
  return (
    <section aria-labelledby="scores" className="mt-10">
      <h2 id="scores" className="text-question font-semibold">
        Scores
      </h2>
      <p role="status" className="mt-1 text-ui text-ink-muted">
        Run of {date(run.startedAt)}.{" "}
        {previous
          ? `Changes are since the run of ${date(previous.startedAt)}.`
          : "This is the first run, so there is nothing to compare."}
      </p>
      <StatGrid className="mt-3 @md:grid-cols-2 @3xl:grid-cols-3">
        {METRICS.map((metric) => {
          const value = metric.value(run.scores);
          return (
            <Stat
              key={metric.label}
              label={metric.label}
              value={value === null ? "n/a" : format(value, metric.unit)}
            >
              <dd className="mt-1 text-ui">
                <Change now={value} before={previous ? metric.value(previous.scores) : null} unit={metric.unit} />
              </dd>
              <dd className="mt-2 text-ui text-ink-muted">{metric.meaning(run.scores)}</dd>
            </Stat>
          );
        })}
      </StatGrid>
    </section>
  );
}

function format(value: number, unit: Metric["unit"]) {
  return unit === "percent" ? `${Math.round(value * 100)}%` : value.toFixed(2);
}

function Change({ now, before, unit }: { now: number | null; before: number | null; unit: Metric["unit"] }) {
  if (now === null || before === null) return <span className="text-ink-muted">no earlier score</span>;

  // In hundredths, rounded first, so the change always matches the two numbers shown.
  const difference = Math.round(now * 100) - Math.round(before * 100);
  const size = Math.abs(difference);
  const amount = unit === "score" ? (size / 100).toFixed(2) : `${size} ${size === 1 ? "point" : "points"}`;
  const Icon = difference > 0 ? ArrowUp : difference < 0 ? ArrowDown : Minus;

  return (
    <span
      className={`inline-flex items-center gap-1.5 ${difference < 0 ? "text-danger" : difference === 0 ? "text-ink-muted" : ""}`}
    >
      <Icon aria-hidden className="size-4" strokeWidth={1.75} />
      {difference === 0 ? "no change" : `${difference > 0 ? "up" : "down"} ${amount}`}
    </span>
  );
}
