import type { TraceSummary } from "@/lib/api";
import { cost, seconds } from "./format";

export function TraceFooter({ sources, trace }: { sources: string; trace: TraceSummary }) {
  return (
    <dl className="mt-6 flex flex-wrap gap-x-6 gap-y-1 border-t border-line pt-3 font-mono text-meta text-ink-muted">
      <div>
        <dt className="sr-only">Sources</dt>
        <dd>{sources}</dd>
      </div>
      <div>
        <dt className="sr-only">Cost of this answer</dt>
        <dd>{cost(trace)}</dd>
      </div>
      <div>
        <dt className="sr-only">Time taken</dt>
        <dd>{seconds(trace)}</dd>
      </div>
    </dl>
  );
}
