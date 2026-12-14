import { BookOpen } from "lucide-react";
import type { Passage, Refusal } from "@/lib/api";
import { count, location } from "./format";
import { TraceFooter } from "./trace-footer";

interface Props {
  refusal: Refusal;
  openChunkId: string | null;
  onOpen: (passage: Passage, opener: HTMLElement) => void;
}

/** "I don't know" is an answer in its own right, so it is set like one and never styled as an error. */
export function RefusalView({ refusal, openChunkId, onOpen }: Props) {
  return (
    <>
      <div className="mt-6">
        <p className="font-serif text-display md:text-display-lg">I don’t know.</p>
        <p className="mt-2 font-serif text-answer">The documents do not cover this.</p>
        <p className="mt-3 max-w-prose text-body text-ink-muted">{refusal.reason}</p>
      </div>

      <section aria-label="Closest passages" className="mt-10">
        <h3 className="text-ui font-semibold">Closest passages</h3>
        <p className="mt-1 text-ui text-ink-muted">None of these answers the question.</p>
        <ul className="mt-4 space-y-6">
          {refusal.closest.map((passage) => (
            <li key={passage.chunkId} className="border-l-2 border-line-strong pl-4">
              <p className="flex flex-wrap items-baseline gap-x-3">
                <span className="text-ui font-medium">{passage.documentTitle}</span>
                <span className="font-mono text-meta text-ink-muted">{location(passage)}</span>
              </p>
              <blockquote className="mt-1 font-serif text-quote text-ink-muted">“{passage.quote}”</blockquote>
              <button
                type="button"
                aria-haspopup="dialog"
                aria-expanded={openChunkId === passage.chunkId}
                aria-label={`Read in context: ${passage.documentTitle}, ${location(passage)}`}
                onClick={(event) => onOpen(passage, event.currentTarget)}
                className="mt-2 inline-flex items-center gap-1.5 rounded-sm py-1 text-ui font-medium text-accent hover:underline"
              >
                <BookOpen aria-hidden className="size-4" strokeWidth={1.75} />
                Read in context
              </button>
            </li>
          ))}
        </ul>
      </section>

      <TraceFooter sources={count(refusal.closest.length, "near passage")} trace={refusal.trace} />
    </>
  );
}
