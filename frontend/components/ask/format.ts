import type { Passage, TraceSummary } from "@/lib/api";

/** "page 14" for PDFs, the section heading for pages without numbers. */
export function location({ page, heading }: Pick<Passage, "page" | "heading">) {
  return page !== null ? `page ${page}` : (heading ?? "");
}

export function cost({ costUsd }: TraceSummary) {
  return `$${costUsd.toFixed(4)}`;
}

export function seconds({ latencyMs }: TraceSummary) {
  const total = latencyMs.embed + latencyMs.retrieve + latencyMs.generate + latencyMs.check;
  return `${(total / 1000).toFixed(1)} s`;
}

export function count(n: number, noun: string) {
  return `${n} ${noun}${n === 1 ? "" : "s"}`;
}
