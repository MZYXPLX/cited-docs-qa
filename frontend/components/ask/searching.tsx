import { count } from "./format";

export function Searching({ documentCount }: { documentCount: number }) {
  return (
    <div className="mt-6">
      <p className="text-ui text-ink-muted">
        Searching {documentCount > 0 ? count(documentCount, "document") : "the documents"}
      </p>
      <div aria-hidden className="mt-3 h-0.5 overflow-hidden bg-line">
        <div className="h-full w-1/3 animate-sweep bg-accent motion-reduce:w-full motion-reduce:opacity-40" />
      </div>
    </div>
  );
}
