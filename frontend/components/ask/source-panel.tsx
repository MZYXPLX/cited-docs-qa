"use client";

import { ExternalLink } from "lucide-react";
import { Dialog } from "radix-ui";
import { useEffect, useRef, useState } from "react";
import { PanelHeader, SidePanel } from "@/components/shell/side-panel";
import { getSourcePassage, NotFoundError, type Passage, type SourcePassage } from "@/lib/api";

export type Selection =
  | {
      /** "evidence" backs the answer. "near" was close but not enough. */
      tone: "evidence" | "near";
      passage: Passage;
      /** Citation number, for evidence only. */
      marker: number | null;
    }
  /** Opened from a link: only the id is known, and no particular words are quoted. */
  | { tone: "linked"; chunkId: string; marker: null };

const chunkOf = (selection: Selection) =>
  selection.tone === "linked" ? selection.chunkId : selection.passage.chunkId;

interface Props {
  selection: Selection | null;
  onClose: () => void;
  /** Gives focus back to the control that opened the panel. */
  onReturnFocus: () => void;
}

export function SourcePanel({ selection, onClose, onReturnFocus }: Props) {
  return (
    <SidePanel
      value={selection}
      keyOf={chunkOf}
      onClose={onClose}
      onReturnFocus={onReturnFocus}
    >
      {(shown) => <PanelBody selection={shown} />}
    </SidePanel>
  );
}

function PanelBody({ selection }: { selection: Selection }) {
  const chunkId = chunkOf(selection);
  const [source, setSource] = useState<SourcePassage | null>(null);
  const [failure, setFailure] = useState<"gone" | "unreachable" | null>(null);
  const mark = useRef<HTMLElement>(null);

  useEffect(() => {
    let current = true;
    getSourcePassage(chunkId).then(
      (loaded) => current && setSource(loaded),
      (error) => current && setFailure(error instanceof NotFoundError ? "gone" : "unreachable"),
    );
    return () => {
      current = false;
    };
  }, [chunkId]);

  useEffect(() => {
    mark.current?.scrollIntoView({ block: "nearest" });
  }, [source]);

  // A link carries the id alone, so its title and place arrive with the passage.
  const known = selection.tone === "linked" ? source : selection.passage;
  const title = known?.documentTitle ?? (failure === "gone" ? "Passage not found" : "Source");
  // With no quote to pick out, a linked passage is highlighted whole.
  const [start, end] =
    selection.tone === "linked"
      ? [0, source?.text.length ?? 0]
      : [selection.passage.startOffset, selection.passage.endOffset];

  return (
    <>
      <PanelHeader title={title} closeLabel="Close source">
        <Dialog.Description className="mt-0.5 flex flex-wrap gap-x-3 font-mono text-meta text-ink-muted">
          {known && known.page !== null && <span>page {known.page}</span>}
          {known?.heading && <span>{known.heading}</span>}
        </Dialog.Description>
        {failure !== "gone" && (
          <p className="mt-2 text-ui text-ink-muted">
            {selection.tone === "evidence" && `Quoted as source ${selection.marker}.`}
            {selection.tone === "near" && "Close to your question, but does not answer it."}
            {selection.tone === "linked" && "Opened from a link. The passage is highlighted."}
          </p>
        )}
      </PanelHeader>

      <div className="min-h-0 flex-1 overflow-y-auto overscroll-contain bg-canvas p-4">
        <div className="rounded-sm border border-line bg-surface px-5 py-6">
          {source ? (
            <div className="space-y-4 font-serif text-quote">
              <p className="text-ink-muted">{source.before}</p>
              <p>
                {source.text.slice(0, start)}
                <mark
                  ref={mark}
                  className={`box-decoration-clone rounded-sm py-0.5 text-ink ${
                    selection.tone === "near" ? "bg-near" : "bg-highlight"
                  }`}
                >
                  {source.text.slice(start, end)}
                </mark>
                {source.text.slice(end)}
              </p>
              <p className="text-ink-muted">{source.after}</p>
              <p className="border-t border-line pt-3 font-mono text-meta break-all text-ink-muted">
                {source.documentKind === "pdf" ? `${source.source}, page ${source.page}` : source.source}
              </p>
            </div>
          ) : (
            <p className={`text-ui ${failure ? "" : "text-ink-muted"}`} role="status">
              {failure === "gone" && "This passage is no longer here. Its document may have been changed or removed."}
              {failure === "unreachable" &&
                (selection.tone === "linked"
                  ? "The passage could not be loaded. Reload the page to try again."
                  : "The passage could not be loaded. Close this and try again.")}
              {!failure && "Loading the passage"}
            </p>
          )}
        </div>
      </div>

      {!failure && (
        <div className="border-t border-line px-5 py-3">
          {/* Does nothing until the documents themselves can be served. */}
          <button
            type="button"
            className="inline-flex h-9 items-center gap-2 rounded-md border border-line-strong px-3 text-ui font-medium hover:bg-accent-wash"
          >
            <ExternalLink aria-hidden className="size-4" strokeWidth={1.75} />
            Open document
          </button>
        </div>
      )}
    </>
  );
}
