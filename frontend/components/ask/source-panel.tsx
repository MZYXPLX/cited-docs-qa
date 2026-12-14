"use client";

import { ExternalLink, X } from "lucide-react";
import { Dialog } from "radix-ui";
import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import { getSourcePassage, type Passage, type SourcePassage } from "@/lib/api";

export interface Selection {
  passage: Passage;
  /** "evidence" backs the answer. "near" was close but not enough. */
  tone: "evidence" | "near";
  /** Citation number, for evidence only. */
  marker: number | null;
}

const WIDE = "(min-width: 64rem)";

function subscribeToWidth(notify: () => void) {
  const query = window.matchMedia(WIDE);
  query.addEventListener("change", notify);
  return () => query.removeEventListener("change", notify);
}

interface Props {
  selection: Selection | null;
  onClose: () => void;
  /** Gives focus back to the control that opened the panel. */
  onReturnFocus: () => void;
}

/**
 * On wide screens a column beside the answer, so sentence and source are read together.
 * On narrow screens a modal sheet from the bottom.
 */
export function SourcePanel({ selection, onClose, onReturnFocus }: Props) {
  const wide = useSyncExternalStore(
    subscribeToWidth,
    () => window.matchMedia(WIDE).matches,
    () => false,
  );
  // Keep the last selection so the panel still has content while it animates out.
  const [shown, setShown] = useState<Selection | null>(selection);
  if (selection && selection !== shown) setShown(selection);

  const content = useRef<HTMLDivElement>(null);
  const chunkId = selection?.passage.chunkId;
  const previousChunkId = useRef(chunkId);

  useEffect(() => {
    // Switching source while open: move focus back into the panel.
    if (chunkId && previousChunkId.current && chunkId !== previousChunkId.current) content.current?.focus();
    previousChunkId.current = chunkId;
  }, [chunkId]);

  return (
    <Dialog.Root open={selection !== null} onOpenChange={(open) => !open && onClose()} modal={!wide}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-40 bg-scrim data-[state=closed]:animate-fade-out data-[state=open]:animate-fade-in" />
        <Dialog.Content
          ref={content}
          tabIndex={-1}
          // Beside the answer, clicking the page must not close the panel.
          onInteractOutside={(event) => wide && event.preventDefault()}
          onCloseAutoFocus={(event) => {
            event.preventDefault();
            onReturnFocus();
          }}
          className="fixed inset-x-0 bottom-0 z-40 flex max-h-[85dvh] flex-col rounded-t-lg border-t border-line bg-surface shadow-2xl data-[state=closed]:animate-sheet-out data-[state=open]:animate-sheet-in lg:top-(--header-height) lg:left-auto lg:max-h-none lg:w-panel lg:rounded-none lg:border-t-0 lg:border-l lg:shadow-none lg:data-[state=closed]:animate-side-out lg:data-[state=open]:animate-side-in"
        >
          {shown && <PanelBody key={shown.passage.chunkId} selection={shown} />}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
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
      <div className="flex items-start gap-3 border-b border-line px-5 py-4">
        <div className="min-w-0 flex-1">
          <Dialog.Title className="text-body font-semibold">{passage.documentTitle}</Dialog.Title>
          <Dialog.Description className="mt-0.5 flex flex-wrap gap-x-3 font-mono text-meta text-ink-muted">
            {passage.page !== null && <span>page {passage.page}</span>}
            {passage.heading && <span>{passage.heading}</span>}
          </Dialog.Description>
          <p className="mt-2 text-ui text-ink-muted">
            {tone === "evidence" ? `Quoted as source ${marker}.` : "Close to your question, but does not answer it."}
          </p>
        </div>
        <Dialog.Close
          aria-label="Close source"
          className="-mr-2 grid size-9 shrink-0 place-items-center rounded-md text-ink-muted hover:bg-accent-wash hover:text-ink"
        >
          <X aria-hidden className="size-5" strokeWidth={1.75} />
        </Dialog.Close>
      </div>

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
