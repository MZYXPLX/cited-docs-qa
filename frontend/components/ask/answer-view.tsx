"use client";

import { Fragment, useState } from "react";
import type { Answer, Citation } from "@/lib/api";
import { CitationMarker } from "./citation-marker";
import { count, location } from "./format";
import { TraceFooter } from "./trace-footer";

interface Props {
  answer: Answer;
  /** Marker of the citation shown in the source panel, if any. */
  openMarker: number | null;
  onOpen: (citation: Citation, opener: HTMLElement) => void;
}

export function AnswerView({ answer, openMarker, onOpen }: Props) {
  const [preview, setPreview] = useState<number | null>(null);
  const lit = preview ?? openMarker;

  return (
    <>
      <p className="mt-5 font-serif text-answer md:text-answer-lg">
        {answer.sentences.map((sentence, index) => (
          <Fragment key={index}>
            {/* The highlighter thread: sentence, marker and quoted source share one colour. */}
            <span
              className={`box-decoration-clone rounded-sm transition-colors ${
                lit !== null && sentence.markers.includes(lit) ? "bg-highlight-soft" : ""
              }`}
            >
              {sentence.text}
            </span>
            {sentence.markers.map((marker) => {
              const citation = answer.citations.find((c) => c.marker === marker);
              return citation ? (
                <CitationMarker
                  key={marker}
                  citation={citation}
                  open={openMarker === marker}
                  onOpen={onOpen}
                  onPreview={setPreview}
                />
              ) : null;
            })}{" "}
          </Fragment>
        ))}
      </p>

      <section aria-label="Sources" className="mt-8">
        <h3 className="text-ui font-semibold">Sources</h3>
        <ol className="mt-2 border-t border-line">
          {answer.citations.map((citation) => (
            <li key={citation.marker} className="border-b border-line">
              <button
                type="button"
                aria-haspopup="dialog"
                aria-expanded={openMarker === citation.marker}
                onClick={(event) => onOpen(citation, event.currentTarget)}
                onPointerEnter={() => setPreview(citation.marker)}
                onPointerLeave={() => setPreview(null)}
                className="group flex w-full gap-3 py-3 text-left"
              >
                <span className="grid size-5 shrink-0 place-items-center rounded-sm bg-accent-wash font-mono text-meta font-medium text-accent group-aria-expanded:bg-highlight group-aria-expanded:text-ink">
                  {citation.marker}
                </span>
                <span className="min-w-0 flex-1">
                  <span className="flex flex-wrap items-baseline gap-x-3">
                    <span className="text-ui font-medium group-hover:text-accent">{citation.documentTitle}</span>
                    <span className="font-mono text-meta text-ink-muted">{location(citation)}</span>
                  </span>
                  <span className="mt-1 line-clamp-2 font-serif text-quote text-ink-muted">“{citation.quote}”</span>
                </span>
              </button>
            </li>
          ))}
        </ol>
      </section>

      <TraceFooter sources={count(answer.citations.length, "source")} trace={answer.trace} />
    </>
  );
}
