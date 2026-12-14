"use client";

import { Tooltip } from "radix-ui";
import type { Citation } from "@/lib/api";
import { location } from "./format";

interface Props {
  citation: Citation;
  open: boolean;
  onOpen: (citation: Citation, opener: HTMLElement) => void;
  /** Lights up the sentence while the marker is hovered or focused. */
  onPreview: (marker: number | null) => void;
}

export function CitationMarker({ citation, open, onOpen, onPreview }: Props) {
  const where = location(citation);

  return (
    <Tooltip.Root>
      <Tooltip.Trigger asChild>
        <button
          type="button"
          aria-label={`Source ${citation.marker}: ${citation.documentTitle}, ${where}`}
          aria-expanded={open}
          aria-haspopup="dialog"
          onClick={(event) => onOpen(citation, event.currentTarget)}
          onPointerEnter={() => onPreview(citation.marker)}
          onPointerLeave={() => onPreview(null)}
          onFocus={(event) => {
            // Focus handed back by the closing panel (marked in AskScreen) should not
            // pop the tooltip up over the answer. preventDefault stops it opening.
            if (event.currentTarget.dataset.returned) {
              delete event.currentTarget.dataset.returned;
              event.preventDefault();
              return;
            }
            onPreview(citation.marker);
          }}
          onBlur={() => onPreview(null)}
          className="relative ml-1 inline-grid size-5 place-items-center rounded-sm bg-accent-wash align-[0.3em] font-mono text-meta leading-none font-medium text-accent after:absolute after:-inset-1 hover:bg-accent hover:text-accent-ink aria-expanded:bg-highlight aria-expanded:text-ink"
        >
          {citation.marker}
        </button>
      </Tooltip.Trigger>
      <Tooltip.Portal>
        <Tooltip.Content
          side="top"
          sideOffset={6}
          className="z-50 rounded-md border border-line bg-surface px-3 py-2 text-ui shadow-lg"
        >
          <p>{citation.documentTitle}</p>
          <p className="font-mono text-meta text-ink-muted">{where}</p>
        </Tooltip.Content>
      </Tooltip.Portal>
    </Tooltip.Root>
  );
}
