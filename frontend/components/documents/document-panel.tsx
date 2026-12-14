"use client";

import { Dialog } from "radix-ui";
import { useEffect, useState } from "react";
import { location } from "@/components/ask/format";
import { PanelHeader, SidePanel } from "@/components/shell/side-panel";
import { getFirstChunks, usingSampleData, type DocumentChunk, type LibraryDocument } from "@/lib/api";
import { StatusLabel } from "./document-status";
import { date, dateTime, extent, fileSize } from "./format";
import { KINDS } from "./kind";

interface Props {
  document: LibraryDocument | null;
  onClose: () => void;
  /** Gives focus back to the control that opened the panel. */
  onReturnFocus: () => void;
}

export function DocumentPanel({ document, onClose, onReturnFocus }: Props) {
  return (
    <SidePanel
      value={document}
      keyOf={({ documentId }) => documentId}
      onClose={onClose}
      onReturnFocus={onReturnFocus}
    >
      {(shown) => <PanelBody document={shown} />}
    </SidePanel>
  );
}

function PanelBody({ document }: { document: LibraryDocument }) {
  const { documentId, status, chunkCount, lastSyncedAt, updatedAt } = document;

  const facts: [label: string, value: string | null][] = [
    [document.kind === "help-page" ? "Address" : "File", document.source],
    ["Length", extent(document)],
    ["Passages", chunkCount === null ? null : String(chunkCount)],
    ["Size", fileSize(document.sizeBytes)],
    ["Added", date(document.addedAt)],
    // A sync reads the source each time, but only changed text is indexed again.
    ["Text changed", updatedAt && dateTime(updatedAt)],
    ["Last synced", lastSyncedAt && dateTime(lastSyncedAt)],
  ];

  return (
    <>
      <PanelHeader title={document.title} closeLabel="Close document details">
        <Dialog.Description className="mt-0.5 font-mono text-meta text-ink-muted">
          {KINDS[document.kind].label}
        </Dialog.Description>
        <p className="mt-2">
          <StatusLabel status={status} />
        </p>
        {status.state === "failed" && <p className="mt-1 text-ui text-danger">{status.reason}</p>}
      </PanelHeader>

      <div className="min-h-0 flex-1 overflow-y-auto overscroll-contain bg-canvas p-4">
        <dl className="grid grid-cols-[auto_1fr] gap-x-6 gap-y-1 px-1">
          {facts.map(([label, value]) => (
            <div key={label} className="col-span-2 grid grid-cols-subgrid items-baseline">
              <dt className="text-ui text-ink-muted">{label}</dt>
              <dd className="font-mono text-meta break-all">
                {value ?? (status.state === "processing" ? "pending" : "none")}
              </dd>
            </div>
          ))}
        </dl>

        {status.state === "ready" && <FirstPassages documentId={documentId} />}
        {status.state === "processing" && (
          <p className="mt-6 px-1 text-ui text-ink-muted">Still being read. Its passages will appear here.</p>
        )}
        {status.state === "failed" && (
          <p className="mt-6 px-1 text-ui text-ink-muted">No passages, so answers cannot quote this document.</p>
        )}
      </div>
    </>
  );
}

function FirstPassages({ documentId }: { documentId: string }) {
  const [chunks, setChunks] = useState<DocumentChunk[] | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let current = true;
    getFirstChunks(documentId).then(
      (loaded) => current && setChunks(loaded),
      () => current && setFailed(true),
    );
    return () => {
      current = false;
    };
  }, [documentId]);

  return (
    <section aria-label="First passages" className="mt-6">
      <h3 className="px-1 text-ui font-semibold">First passages</h3>
      <div className="mt-2 rounded-sm border border-line bg-surface px-5">
        {failed ? (
          <p className="py-5 text-ui">The passages could not be loaded. Close this and try again.</p>
        ) : !chunks ? (
          <p className="py-5 text-ui text-ink-muted" role="status">
            Loading the passages
          </p>
        ) : chunks.length === 0 ? (
          <p className="py-5 text-ui text-ink-muted">
            {usingSampleData
              ? "This preview does not read the files you add, so there is nothing to show."
              : "There are no passages to show."}
          </p>
        ) : (
          <ol>
            {chunks.map((chunk) => (
              <li key={chunk.chunkId} className="border-b border-line py-4 last:border-b-0">
                <p className="flex flex-wrap gap-x-3 font-mono text-meta text-ink-muted">
                  <span>{location(chunk)}</span>
                  {chunk.page !== null && chunk.heading && <span>{chunk.heading}</span>}
                </p>
                <p className="mt-1.5 font-serif text-quote">{chunk.text}</p>
              </li>
            ))}
          </ol>
        )}
      </div>
    </section>
  );
}
