"use client";

import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import { DemoNotice } from "@/components/shell/notice";
import { useAbout } from "@/components/shell/use-about";
import { listDocuments, usingSampleData, type LibraryDocument } from "@/lib/api";
import { DocumentPanel } from "./document-panel";
import { DropZone } from "./drop-zone";
import { message } from "./format";
import { HelpCentre } from "./help-centre";
import { Library } from "./library";
import { UploadList } from "./upload-list";
import { useUploads } from "./use-uploads";

export function DocumentsScreen() {
  const [documents, setDocuments] = useState<LibraryDocument[] | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [openId, setOpenId] = useState<string | null>(null);
  const opener = useRef<HTMLElement | null>(null);

  const refresh = useCallback(() => {
    listDocuments().then(
      (loaded) => {
        setDocuments(loaded);
        setLoadError(null);
      },
      (error) => setLoadError(message(error)),
    );
  }, []);

  useEffect(refresh, [refresh]);

  // A document being read changes on its own, so ask again until none is.
  const processing = documents?.some((document) => document.status.state === "processing") ?? false;
  useEffect(() => {
    if (!processing) return;
    const timer = setInterval(refresh, 1000);
    return () => clearInterval(timer);
  }, [processing, refresh]);

  // Next keeps this page's state when you leave it, so close the panel on the way out.
  useLayoutEffect(() => () => setOpenId(null), []);

  const uploads = useUploads(refresh);
  const about = useAbout();
  const readOnly = about?.writesEnabled === false;
  const open = documents?.find((document) => document.documentId === openId) ?? null;

  return (
    <div className={`transition-[padding] duration-200 ${open ? "lg:pr-panel" : ""}`}>
      <main className="@container mx-auto max-w-library px-4 pt-8 pb-20 md:px-6 md:pt-14">
        <h1 className="font-serif text-display md:text-display-lg">Documents</h1>
        <p className="mt-3 text-body text-ink-muted">
          Answers can only quote what is here.{!readOnly && " Add files, or sync the help centre."}
        </p>
        {usingSampleData && (
          <p className="mt-2 text-ui text-ink-muted">Sample data: these documents are invented.</p>
        )}
        {readOnly && (
          <DemoNotice
            className="mt-5"
            repositoryUrl={about.repositoryUrl}
            cannot="files cannot be added and the help centre cannot be synced"
          />
        )}

        <div className="mt-8 grid gap-6 @2xl:grid-cols-[minmax(0,3fr)_minmax(0,2fr)] @2xl:gap-4">
          <DropZone onFiles={uploads.add} off={readOnly} />
          <HelpCentre onSynced={refresh} off={readOnly} />
        </div>

        <p role="status" className="sr-only">
          {uploads.announcement}
        </p>
        <UploadList
          items={uploads.items}
          onRetry={uploads.retry}
          onDismiss={uploads.dismiss}
          onClear={uploads.clearFinished}
        />

        {loadError && (
          <div className="mt-10">
            <p className="text-body">The documents could not be loaded. {loadError}</p>
            <button
              type="button"
              onClick={refresh}
              className="mt-3 h-9 rounded-md border border-line-strong px-3 text-ui font-medium hover:bg-accent-wash"
            >
              Try again
            </button>
          </div>
        )}

        {documents ? (
          <Library
            documents={documents}
            openId={openId}
            onOpen={(documentId, from) => {
              opener.current = from;
              setOpenId(documentId);
            }}
          />
        ) : (
          !loadError && (
            <p role="status" className="mt-10 text-ui text-ink-muted">
              Loading the documents
            </p>
          )
        )}
      </main>

      <DocumentPanel
        document={open}
        onClose={() => setOpenId(null)}
        onReturnFocus={() => opener.current?.focus()}
      />
    </div>
  );
}
