// A random id for this browser, so that the hosted demo can show a visitor the traces of their own
// questions and nobody else's (D11). It says nothing about who they are.
const KEY = "cited-docs.visitor";
const HEADER = "X-Visitor-Id";

/** Stands in when storage is blocked: the id then lasts only as long as the page. */
let unsaved: string | null = null;

function visitorId(): string {
  try {
    const kept = window.localStorage.getItem(KEY);
    if (kept) return kept;
  } catch {
    // Storage blocked.
  }
  unsaved ??= crypto.randomUUID();
  try {
    window.localStorage.setItem(KEY, unsaved);
  } catch {
    // Storage blocked or full.
  }
  return unsaved;
}

/** The header that names this browser. */
export function visitorHeader(): Record<string, string> {
  return typeof window === "undefined" ? {} : { [HEADER]: visitorId() };
}
