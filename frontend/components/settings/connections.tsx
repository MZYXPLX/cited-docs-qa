"use client";

import { Check, CircleDashed } from "lucide-react";
import Link from "next/link";
import { count } from "@/components/ask/format";
import { dateTime } from "@/components/documents/format";
import { getConnections, getSource, type HelpCentreSource, type ServiceKey } from "@/lib/api";
import { Pending } from "./pending";
import { useLoad } from "./use-load";

/** `demo` is the public demo, where the help centre cannot be synced. */
export function Connections({ demo }: { demo: boolean }) {
  const connections = useLoad(getConnections);
  const source = useLoad(getSource);
  const data = connections.data;

  return (
    <section aria-labelledby="connections" className="mt-12">
      <h2 id="connections" className="text-question font-semibold">
        Connections
      </h2>
      {data && source.data ? (
        <div className="mt-3 divide-y divide-line rounded-md border border-line bg-surface">
          <Connection name="Slack" on={data.slack.connected} status={data.slack.connected ? "Connected" : "Not connected"}>
            <p className="text-ui text-ink-muted">
              {data.slack.connected
                ? "Both tokens are set. While the bot is running, staff can mention Cited Docs or send it a message, and it replies in a thread with quoted sources."
                : "To connect it, follow “Slack” in the project’s README."}
            </p>
          </Connection>

          <HelpCentreConnection source={source.data} demo={demo} />

          <div className="p-4">
            <h3 className="text-ui font-semibold">Service keys</h3>
            <p className="mt-1 text-ui text-ink-muted">Set on the server. Their values are never sent to this page.</p>
            <Keys keys={data.keys} />
          </div>
        </div>
      ) : (
        <Pending
          what="the connections"
          error={connections.error ?? source.error}
          onRetry={() => {
            connections.retry();
            source.retry();
          }}
        />
      )}
    </section>
  );
}

function HelpCentreConnection({ source, demo }: { source: HelpCentreSource; demo: boolean }) {
  const { sitemapUrl, pagesFound, lastSyncedAt } = source;
  if (!sitemapUrl) {
    return (
      <Connection name="Help centre" on={false} status="Not set up">
        <p className="text-ui text-ink-muted">Its sitemap address is set on the server.</p>
      </Connection>
    );
  }
  return (
    <Connection
      name="Help centre"
      on={lastSyncedAt !== null}
      status={lastSyncedAt ? `Synced ${dateTime(lastSyncedAt)}` : "Not synced yet"}
    >
      <p className="flex flex-wrap gap-x-4 font-mono text-meta">
        <span className="break-all">{sitemapUrl}</span>
        <span className="text-ink-muted">{count(pagesFound, "page")} found</span>
      </p>
      {!demo && (
        <p className="mt-1 text-ui text-ink-muted">
          Sync it from{" "}
          <Link href="/documents" className="rounded-sm text-accent underline underline-offset-2">
            Documents
          </Link>
          .
        </p>
      )}
    </Connection>
  );
}

interface ConnectionProps {
  name: string;
  /** Whether it is working now. */
  on: boolean;
  status: string;
  children: React.ReactNode;
}

function Connection({ name, on, status, children }: ConnectionProps) {
  return (
    <div className="p-4">
      <div className="flex flex-wrap items-center justify-between gap-x-4">
        <h3 className="text-ui font-semibold">{name}</h3>
        <State on={on}>{status}</State>
      </div>
      <div className="mt-1">{children}</div>
    </div>
  );
}

function State({ on, children }: { on: boolean; children: React.ReactNode }) {
  const Icon = on ? Check : CircleDashed;
  return (
    <span className={`inline-flex items-center gap-1.5 text-ui ${on ? "" : "text-ink-muted"}`}>
      <Icon aria-hidden className={`size-4 shrink-0 ${on ? "text-accent" : ""}`} strokeWidth={1.75} />
      {children}
    </span>
  );
}

function Keys({ keys }: { keys: ServiceKey[] }) {
  return (
    <ul className="mt-2 border-t border-line">
      {keys.map((key) => (
        <li key={key.variable} className="flex items-center gap-4 border-b border-line py-2.5 last:border-b-0 last:pb-0">
          <div className="min-w-0 flex-1">
            <p className="text-ui font-medium">{key.service}</p>
            <p className="font-mono text-meta break-all text-ink-muted">{key.variable}</p>
          </div>
          <State on={key.isSet}>{key.isSet ? "Set" : "Not set"}</State>
        </li>
      ))}
    </ul>
  );
}
