import type { Passage, TraceSummary } from "@/lib/api";

/** "page 14" for PDFs, the section heading for pages without numbers. */
export function location({ page, heading }: Pick<Passage, "page" | "heading">) {
  return page !== null ? `page ${page}` : (heading ?? "");
}

/** A single question costs a fraction of a cent, so small amounts keep five places. */
export function usd(amount: number) {
  if (amount === 0) return "$0";
  if (amount < 0.00001) return "under $0.00001";
  if (amount < 0.01) return `$${amount.toFixed(5)}`;
  return `$${amount.toFixed(amount < 1 ? 3 : 2)}`;
}

export function cost({ costUsd }: TraceSummary) {
  return usd(costUsd);
}

export function totalMs({ latencyMs }: TraceSummary) {
  return latencyMs.embed + latencyMs.retrieve + latencyMs.generate + latencyMs.check;
}

export function seconds(trace: TraceSummary) {
  return duration(totalMs(trace), 1);
}

export function duration(ms: number, places = 2) {
  return `${(ms / 1000).toFixed(places)} s`;
}

export function count(n: number, noun: string) {
  return `${n} ${noun}${n === 1 ? "" : "s"}`;
}
