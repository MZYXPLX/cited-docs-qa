import { Check, CircleHelp, TriangleAlert } from "lucide-react";
import type { Channel, TraceRecord } from "@/lib/api";

export const CHANNELS: Record<Channel, string> = {
  web: "Web",
  slack: "Slack",
  cli: "Command line",
  eval: "Evaluation",
};

/** What the list can be narrowed to. Evaluation runs are not listed with the rest. */
export const LISTED_CHANNELS: Channel[] = ["web", "slack", "cli"];

export const ASKED: Record<Channel, string> = {
  web: "asked on Web",
  slack: "asked on Slack",
  cli: "asked from the command line",
  eval: "asked by an evaluation run",
};

export const OUTCOMES: Record<TraceRecord["outcome"], string> = {
  answered: "Answered",
  unknown: "I don’t know",
  error: "Failed",
};

/** "I don't know" is a proper reply, so only a question that got no reply is set as an error. */
export function OutcomeLabel({ outcome }: { outcome: TraceRecord["outcome"] }) {
  const Icon = { answered: Check, unknown: CircleHelp, error: TriangleAlert }[outcome];
  const failed = outcome === "error";
  return (
    <span className={`inline-flex items-center gap-1.5 whitespace-nowrap ${failed ? "text-danger" : ""}`}>
      <Icon aria-hidden className={`size-4 shrink-0 ${failed ? "" : "text-ink-muted"}`} strokeWidth={1.75} />
      {OUTCOMES[outcome]}
    </span>
  );
}
