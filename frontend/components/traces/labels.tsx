import { Check, CircleHelp } from "lucide-react";
import type { Channel, TraceRecord } from "@/lib/api";

export const CHANNELS: Record<Channel, string> = { web: "Web", slack: "Slack" };

export const OUTCOMES: Record<TraceRecord["outcome"], string> = { answered: "Answered", unknown: "I don’t know" };

/** "I don't know" is a proper reply, so neither outcome is set as an error. */
export function OutcomeLabel({ outcome }: { outcome: TraceRecord["outcome"] }) {
  const Icon = outcome === "answered" ? Check : CircleHelp;
  return (
    <span className="inline-flex items-center gap-1.5 whitespace-nowrap">
      <Icon aria-hidden className="size-4 shrink-0 text-ink-muted" strokeWidth={1.75} />
      {OUTCOMES[outcome]}
    </span>
  );
}
