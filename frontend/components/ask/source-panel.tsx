"use client";

import { ExternalLink } from "lucide-react";
import { Dialog } from "radix-ui";
import { useEffect, useRef, useState } from "react";
import { PanelHeader, SidePanel } from "@/components/shell/side-panel";
import { getSourcePassage, type Passage, type SourcePassage } from "@/lib/api";

export interface Selection {
  passage: Passage;
  /** "evidence" backs the answer. "near" was close but not enough. */
  tone: "evidence" | "near";
  /** Citation number, for evidence only. */
  marker: number | null;
}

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
      keyOf={({ passage }) => passage.chunkId}
      onClose={onClose}
      onReturnFocus={onReturnFocus}
    >
      {(shown) => <PanelBody selection={shown} />}
    </SidePanel>
  );
}

function PanelBody({ selection }: { selection: Selection }) {
  const { passage, tone, marker } = selection;
  const [source, setSource] = useState<SourcePassage | null>(null);
  const [failed, setFailed] = useState(false);
  const mark = useRef<HTMLElement>(null);

  useEffect(() => {
    let current = true;
    getSourcePassage(passage.chunkId).then(
      (loaded) => current && setSource(loaded),
      () => current && setFailed(true),
    );
    return () => {
      current = false;
    };
  }, [passage.chunkId]);

  useEffect(() => {
    mark.current?.scrollIntoView({ block: "nearest" });
  }, [source]);

  return (
    <>
      <PanelHeader title={passage.documentTitle} closeLabel="Close source">
        <Dialog.Description className="mt-0.5 flex flex-wrap gap-x-3 font-mono text-meta text-ink-muted">
          {passage.page !== null && <span>page {passage.page}</span>}
          {passage.heading && <span>{passage.heading}</span>}
        </Dialog.Description>
        <p className="mt-2 text-ui text-ink-muted">
          {tone === "evidence" ? `Quoted as source ${marker}.` : "Close to your question, but does not answer it."}
        </p>
      </PanelHeader>

      <div className="min-h-0 flex-1 overflow-y-auto overscroll-contain bg-canvas p-4">
        <div className="rounded-sm border border-line bg-surface px-5 py-6">
          {failed ? (
            <p className="text-ui">The passage could not be loaded. Close this and try again.</p>
          ) : source ? (
            <div className="space-y-4 font-serif text-quote">
              <p className="text-ink-muted">{source.before}</p>
              <p>
                {source.text.slice(0, passage.startOffset)}
                <mark
                  ref={mark}
                  className={`box-decoration-clone rounded-sm py-0.5 text-ink ${
                    tone === "evidence" ? "bg-highlight" : "bg-near"
                  }`}
                >
                  {source.text.slice(passage.startOffset, passage.endOffset)}
                </mark>
                {source.text.slice(passage.endOffset)}
              </p>
              <p className="text-ink-muted">{source.after}</p>
              <p className="border-t border-line pt-3 font-mono text-meta break-all text-ink-muted">
                {source.documentKind === "pdf" ? `${source.source}, page ${source.page}` : source.source}
              </p>
            </div>
          ) : (
            <p className="text-ui text-ink-muted" role="status">
              Loading the passage
            </p>
          )}
        </div>
      </div>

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
    </>
  );
}
