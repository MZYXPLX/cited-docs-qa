"use client";

import { Upload } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { usingSampleData } from "@/lib/api";

const ACCEPT = ".pdf,.md,.markdown,.html,.htm";

const hasFiles = (transfer: DataTransfer | null) => transfer?.types.includes("Files") ?? false;

interface Props {
  onFiles: (files: File[]) => void;
  /** Files cannot be added here, so there is nothing to press and nothing takes a drop. */
  off: boolean;
}

export function DropZone({ onFiles, off }: Props) {
  const [over, setOver] = useState(false);
  const input = useRef<HTMLInputElement>(null);

  // A file dropped beside the zone would otherwise replace the page with that file.
  useEffect(() => {
    const ignore = (event: DragEvent) => {
      if (event.defaultPrevented || !hasFiles(event.dataTransfer)) return;
      event.preventDefault();
      if (event.dataTransfer) event.dataTransfer.dropEffect = "none";
    };
    window.addEventListener("dragover", ignore);
    window.addEventListener("drop", ignore);
    return () => {
      window.removeEventListener("dragover", ignore);
      window.removeEventListener("drop", ignore);
    };
  }, []);

  if (off) {
    return (
      <section aria-labelledby="add-files" className="flex flex-col">
        <h2 id="add-files" className="text-ui font-semibold">
          Add files
        </h2>
        <p className="mt-2 flex flex-1 items-center rounded-md border border-dashed border-line p-4 text-ui text-ink-muted">
          Adding files is off in this demo.
        </p>
      </section>
    );
  }

  return (
    <section aria-labelledby="add-files" className="flex flex-col">
      <h2 id="add-files" className="text-ui font-semibold">
        Add files
      </h2>
      <div
        onDragOver={(event) => {
          if (!hasFiles(event.dataTransfer)) return;
          event.preventDefault();
          event.dataTransfer.dropEffect = "copy";
          setOver(true);
        }}
        onDragLeave={(event) => {
          if (!event.currentTarget.contains(event.relatedTarget as Node | null)) setOver(false);
        }}
        onDrop={(event) => {
          if (!hasFiles(event.dataTransfer)) return;
          event.preventDefault();
          setOver(false);
          onFiles(Array.from(event.dataTransfer.files));
        }}
        className={`mt-2 flex flex-1 flex-wrap items-center gap-x-4 gap-y-3 rounded-md border border-dashed p-4 ${
          over ? "border-accent bg-accent-wash" : "border-line-strong bg-surface"
        }`}
      >
        <div className="min-w-48 flex-1">
          {/* Nothing to drag on a phone, where the button is enough. */}
          <p className="hidden text-body md:block">Drop files here, or choose them.</p>
          <p className="text-ui text-ink-muted md:mt-0.5">PDF, Markdown or HTML.</p>
        </div>
        <button
          type="button"
          onClick={() => input.current?.click()}
          className="inline-flex h-10 items-center gap-2 rounded-md bg-accent px-4 text-ui font-medium text-accent-ink hover:opacity-90"
        >
          <Upload aria-hidden className="size-4" strokeWidth={1.75} />
          Choose files
        </button>
        <input
          ref={input}
          type="file"
          multiple
          accept={ACCEPT}
          aria-label="Files to add"
          tabIndex={-1}
          className="hidden"
          onChange={(event) => {
            onFiles(Array.from(event.target.files ?? []));
            // Lets the same file be chosen again.
            event.target.value = "";
          }}
        />
      </div>
      {usingSampleData && (
        <p className="mt-2 text-ui text-ink-muted">
          In this preview nothing is sent anywhere. A PDF with “scan” in its name fails, to show that state.
        </p>
      )}
    </section>
  );
}
