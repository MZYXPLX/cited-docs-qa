import { count } from "@/components/ask/format";
import type { LibraryDocument } from "@/lib/api";

const DATE = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", year: "numeric" });
const TIME = new Intl.DateTimeFormat("en-GB", { hour: "2-digit", minute: "2-digit" });

export function date(iso: string) {
  return DATE.format(new Date(iso));
}

export function dateTime(iso: string) {
  return `${date(iso)}, ${TIME.format(new Date(iso))}`;
}

export function fileSize(bytes: number) {
  if (bytes < 1_000_000) return `${Math.max(1, Math.round(bytes / 1_000))} KB`;
  return `${(bytes / 1_000_000).toFixed(1)} MB`;
}

/** "38 pages" or "5 sections", once the document has been read. */
export function extent({ extent }: LibraryDocument) {
  return extent ? count(extent.count, extent.unit) : null;
}

export function message(error: unknown) {
  return error instanceof Error ? error.message : "Something went wrong.";
}
