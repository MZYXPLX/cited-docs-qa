"use client";

import { RefreshCw } from "lucide-react";
import { useEffect, useState } from "react";
import { count } from "@/components/ask/format";
import { getSource, syncSource, type HelpCentreSource } from "@/lib/api";
import { dateTime, message } from "./format";

/** "every 30 minutes", "every hour", "every 6 hours". */
function every(minutes: number) {
  if (minutes % 60 !== 0) return `every ${count(minutes, "minute")}`;
  return minutes === 60 ? "every hour" : `every ${count(minutes / 60, "hour")}`;
}

interface Props {
  onSynced: () => void;
  /** Syncing cannot be started here, so what is known is shown with no button. */
  off: boolean;
}

export function HelpCentre({ onSynced, off }: Props) {
  const [source, setSource] = useState<HelpCentreSource | null>(null);
  const [syncing, setSyncing] = useState(false);
  /** How the last sync or the first load went, in words. */
  const [note, setNote] = useState("");

  useEffect(() => {
    getSource().then(setSource, (error) => setNote(message(error)));
  }, []);

  async function sync() {
    if (syncing) return;
    setSyncing(true);
    setNote("");
    try {
      const result = await syncSource();
      setSource(result.source);
      const found = result.newPages > 0 ? `${count(result.newPages, "new page")}.` : "No new pages.";
      // Pages gone from the sitemap are taken out of the library, and their passages with them.
      const removed = result.removedPages > 0 ? ` ${count(result.removedPages, "page")} gone from the site, removed.` : "";
      setNote(`Synced. ${found}${removed}`);
      onSynced();
    } catch (error) {
      setNote(`The sync did not finish. ${message(error)}`);
    }
    setSyncing(false);
  }

  return (
    <section aria-labelledby="help-centre" className="flex flex-col">
      <h2 id="help-centre" className="text-ui font-semibold">
        Help centre
      </h2>
      <div className="mt-2 flex flex-1 flex-col justify-between gap-3 rounded-md border border-line bg-surface p-4">
        <dl className="font-mono text-meta">
          <dt className="sr-only">Sitemap address</dt>
          <dd className="break-all">{source ? (source.sitemapUrl ?? "Not set up on the server.") : "Loading"}</dd>
          {source?.sitemapUrl && (
            <div className="mt-1 flex flex-wrap gap-x-4 text-ink-muted">
              <div>
                <dt className="sr-only">Pages in the sitemap</dt>
                <dd>{count(source.pagesFound, "page")} found</dd>
              </div>
              <div className="flex gap-1.5">
                <dt>synced</dt>
                <dd>{source.lastSyncedAt ? dateTime(source.lastSyncedAt) : "never"}</dd>
              </div>
              {source.syncEveryMinutes && (
                <div className="flex gap-1.5">
                  <dt>again</dt>
                  <dd>{every(source.syncEveryMinutes)}</dd>
                </div>
              )}
            </div>
          )}
        </dl>

        {syncing && (
          <div aria-hidden className="h-0.5 overflow-hidden bg-line">
            <div className="h-full w-1/3 animate-sweep bg-accent motion-reduce:w-full motion-reduce:opacity-40" />
          </div>
        )}

        <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
          {off ? (
            <p className="text-ui text-ink-muted">Syncing is off in this demo.</p>
          ) : (
            <button
              type="button"
              onClick={sync}
              aria-disabled={syncing}
              disabled={source !== null && !source.sitemapUrl}
              className="inline-flex h-9 items-center gap-2 rounded-md border border-line-strong px-3 text-ui font-medium hover:bg-accent-wash aria-disabled:cursor-default aria-disabled:text-ink-muted aria-disabled:hover:bg-transparent disabled:cursor-default disabled:text-ink-muted disabled:hover:bg-transparent"
            >
              <RefreshCw aria-hidden className={`size-4 ${syncing ? "animate-spin" : ""}`} strokeWidth={1.75} />
              {syncing ? "Syncing" : "Sync now"}
            </button>
          )}
          <p role="status" className="text-ui text-ink-muted">
            {syncing ? <span className="sr-only">Syncing the help centre</span> : note}
          </p>
        </div>
      </div>
    </section>
  );
}
