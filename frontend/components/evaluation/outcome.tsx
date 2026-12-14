// How one evaluated question went, in words with an icon beside them.
import { Check, CircleDashed, CircleHelp, TriangleAlert, X } from "lucide-react";
import type { EvalResult } from "@/lib/api";

const VERDICTS = {
  correct: { label: "Correct", Icon: Check, text: "text-ink" },
  partial: { label: "Partly", Icon: CircleDashed, text: "text-ink" },
  wrong: { label: "Wrong", Icon: X, text: "text-danger" },
} as const;

/** Anything short of the right reply, the right passage and exact quotes. */
export function failed({ type, refused, verdict, quotesVerified, rank }: EvalResult) {
  if (type === "unanswerable") return !refused;
  return refused || verdict !== "correct" || quotesVerified === false || rank === null || rank > 5;
}

function Label({ Icon, text, children }: { Icon: typeof Check; text: string; children: React.ReactNode }) {
  return (
    <span className={`inline-flex items-center gap-1.5 whitespace-nowrap ${text}`}>
      <Icon aria-hidden className="size-4 shrink-0" strokeWidth={1.75} />
      {children}
    </span>
  );
}

export function AnswerLabel({ result }: { result: EvalResult }) {
  if (result.refused) {
    // Saying it is right when no document answers, and a miss when one does.
    return (
      <Label Icon={CircleHelp} text={result.type === "answerable" ? "text-danger" : "text-ink"}>
        I don’t know
      </Label>
    );
  }
  const { label, Icon, text } = VERDICTS[result.verdict ?? "wrong"];
  return (
    <Label Icon={Icon} text={text}>
      {label}
    </Label>
  );
}

export function QuotesLabel({ result }: { result: EvalResult }) {
  if (result.quotesVerified === null) return <span className="text-ink-muted">none</span>;
  return result.quotesVerified ? (
    <Label Icon={Check} text="text-ink">
      Verified
    </Label>
  ) : (
    <Label Icon={TriangleAlert} text="text-danger">
      Not found
    </Label>
  );
}

/** Whether "I don't know" was said when it should have been. "n/a" when neither side applies. */
export function RefusalLabel({ result: { type, refused } }: { result: EvalResult }) {
  if (type === "answerable" && !refused) return <span className="text-ink-muted">n/a</span>;
  const right = type === "unanswerable" && refused;
  return <span className={right ? "" : "text-danger"}>{right ? "Yes" : "No"}</span>;
}

export function rankText({ type, rank }: EvalResult) {
  if (type === "unanswerable") return "n/a";
  return rank === null ? "not retrieved" : `${rank}`;
}

export function RankLabel({ result }: { result: EvalResult }) {
  const { type, rank } = result;
  const missed = type === "answerable" && (rank === null || rank > 5);
  const tone = type === "unanswerable" ? "text-ink-muted" : missed ? "text-danger" : "";
  return (
    <span className={tone}>
      {rankText(result)}
      {rank !== null && rank > 5 && ", below top 5"}
    </span>
  );
}
