import { FileText, Globe } from "lucide-react";
import type { DocumentSummary } from "@/lib/api";

export function DocumentList({ documents }: { documents: DocumentSummary[] }) {
  return (
    <section aria-label="Documents searched">
      <h2 className="text-ui font-semibold">Answers come from these documents</h2>
      <ul className="mt-3 grid gap-x-8 gap-y-4 sm:grid-cols-2">
        {documents.map((document) => {
          const Icon = document.kind === "pdf" ? FileText : Globe;
          return (
            <li key={document.documentId} className="flex gap-2.5">
              <Icon aria-hidden className="mt-0.5 size-4 shrink-0 text-ink-muted" strokeWidth={1.75} />
              <div className="min-w-0">
                <p className="text-ui">{document.title}</p>
                <p className="truncate font-mono text-meta text-ink-muted">{document.source}</p>
              </div>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
