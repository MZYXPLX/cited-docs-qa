"use client";

import { ArrowDown, ArrowUp, Search } from "lucide-react";
import { useState } from "react";
import { count } from "@/components/ask/format";
import type { DocumentKind, LibraryDocument } from "@/lib/api";
import { StatusLabel } from "./document-status";
import { date, extent, plain } from "./format";
import { KINDS } from "./kind";

type SortKey = "title" | "synced";
type Direction = "ascending" | "descending";
type Sort = { key: SortKey; direction: Direction };

// Short enough to fit half a phone's width.
const SORTS: { label: string; sort: Sort }[] = [
  { label: "Newest sync", sort: { key: "synced", direction: "descending" } },
  { label: "Oldest sync", sort: { key: "synced", direction: "ascending" } },
  { label: "Title, A to Z", sort: { key: "title", direction: "ascending" } },
  { label: "Title, Z to A", sort: { key: "title", direction: "descending" } },
];

const sortValue = ({ key, direction }: Sort) => `${key}-${direction}`;

/** A document not read yet counts as the newest, so new uploads show at the top. */
const syncedTime = ({ lastSyncedAt, status }: LibraryDocument) => {
  if (lastSyncedAt) return Date.parse(lastSyncedAt);
  return status.state === "processing" ? Number.MAX_SAFE_INTEGER : 0;
};

function compare({ key, direction }: Sort) {
  const sign = direction === "ascending" ? 1 : -1;
  return (a: LibraryDocument, b: LibraryDocument) =>
    sign * (key === "title" ? a.title.localeCompare(b.title) : syncedTime(a) - syncedTime(b)) ||
    a.title.localeCompare(b.title);
}

/** What an empty cell says: still coming, or never going to. */
const missing = ({ status }: LibraryDocument) => (status.state === "processing" ? "pending" : "none");

/** Whether the text last changed on an earlier day than the last sync, which is worth saying. */
const changedEarlier = ({ updatedAt, lastSyncedAt }: LibraryDocument) =>
  updatedAt !== null && lastSyncedAt !== null && date(updatedAt) !== date(lastSyncedAt);

const CONTROL = "h-9 rounded-md border border-line-strong bg-surface text-ui";

interface Props {
  documents: LibraryDocument[];
  openId: string | null;
  onOpen: (documentId: string, opener: HTMLElement) => void;
}

export function Library({ documents, openId, onOpen }: Props) {
  const [query, setQuery] = useState("");
  const [kind, setKind] = useState<DocumentKind | "all">("all");
  const [sort, setSort] = useState<Sort>(SORTS[0].sort);

  const wanted = plain(query.trim());
  const shown = documents
    .filter((document) => kind === "all" || document.kind === kind)
    .filter((document) => plain(`${document.title} ${document.source}`).includes(wanted))
    .sort(compare(sort));
  const filtered = wanted !== "" || kind !== "all";

  return (
    <section aria-labelledby="library" className="mt-10">
      <div className="flex flex-wrap items-baseline gap-x-3">
        <h2 id="library" className="text-question font-semibold">
          Library
        </h2>
        {documents.length > 0 && (
          <p role="status" className="font-mono text-meta text-ink-muted">
            {filtered ? `${shown.length} of ${count(documents.length, "document")}` : count(documents.length, "document")}
          </p>
        )}
      </div>

      {documents.length === 0 ? (
        <div className="mt-3 border-y border-line py-10 text-center">
          <p className="font-serif text-question">No documents yet.</p>
          <p className="mt-2 text-ui text-ink-muted">
            Add files or sync the help centre, so that answers have something to quote.
          </p>
        </div>
      ) : (
        <div className="@container">
          <div className="mt-3 flex flex-wrap gap-2">
            <div className="relative min-w-0 flex-1 basis-full @md:basis-56">
              <Search
                aria-hidden
                className="pointer-events-none absolute top-2.5 left-2.5 size-4 text-ink-muted"
                strokeWidth={1.75}
              />
              <input
                type="search"
                value={query}
                onChange={(event) => setQuery(event.target.value)}
                aria-label="Search by title or file name"
                placeholder="Search by title or file name"
                className={`${CONTROL} w-full pr-2.5 pl-8 placeholder:text-ink-muted`}
              />
            </div>
            <select
              aria-label="Kind of document"
              value={kind}
              onChange={(event) => setKind(event.target.value as DocumentKind | "all")}
              className={`${CONTROL} flex-1 px-2 @md:flex-none`}
            >
              <option value="all">All kinds</option>
              {Object.entries(KINDS).map(([value, { label }]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
            {/* The table sorts from its column headings, the list from here. */}
            <select
              aria-label="Sort by"
              value={sortValue(sort)}
              onChange={(event) => setSort(SORTS.find((option) => sortValue(option.sort) === event.target.value)!.sort)}
              className={`${CONTROL} min-w-0 flex-1 px-2 @md:flex-none @2xl:hidden`}
            >
              {SORTS.map((option) => (
                <option key={option.label} value={sortValue(option.sort)}>
                  {option.label}
                </option>
              ))}
            </select>
          </div>

          {shown.length === 0 ? (
            <div className="mt-3 border-y border-line py-8 text-center">
              <p className="text-body">No documents match.</p>
              <button
                type="button"
                onClick={() => {
                  setQuery("");
                  setKind("all");
                }}
                className="mt-3 h-9 rounded-md border border-line-strong px-3 text-ui font-medium hover:bg-accent-wash"
              >
                Clear search and filter
              </button>
            </div>
          ) : (
            <>
              <Table documents={shown} sort={sort} onSort={setSort} openId={openId} onOpen={onOpen} />
              <List documents={shown} openId={openId} onOpen={onOpen} />
            </>
          )}
        </div>
      )}
    </section>
  );
}

function Table({ documents, sort, onSort, openId, onOpen }: Props & { sort: Sort; onSort: (sort: Sort) => void }) {
  const sortable = (key: SortKey, label: string, first: Direction, className: string) => {
    const active = sort.key === key;
    const next: Direction = active ? (sort.direction === "ascending" ? "descending" : "ascending") : first;
    const Arrow = sort.direction === "ascending" ? ArrowUp : ArrowDown;
    return (
      <th scope="col" aria-sort={active ? sort.direction : undefined} className={`px-2 font-medium ${className}`}>
        <button
          type="button"
          onClick={() => onSort({ key, direction: next })}
          className={`inline-flex items-center gap-1 rounded-sm py-2 hover:text-ink ${active ? "text-ink" : ""}`}
        >
          {label}
          <Arrow aria-hidden className={`size-3.5 ${active ? "" : "invisible"}`} strokeWidth={2} />
        </button>
      </th>
    );
  };

  return (
    <table className="mt-3 hidden w-full table-fixed border-collapse text-left @2xl:table">
      <thead className="border-b border-line-strong text-meta text-ink-muted">
        <tr>
          {sortable("title", "Title", "ascending", "")}
          <th scope="col" className="hidden w-24 px-2 font-medium @4xl:table-cell">
            Kind
          </th>
          <th scope="col" className="hidden w-28 px-2 font-medium @3xl:table-cell">
            Length
          </th>
          <th scope="col" className="hidden w-24 px-2 text-right font-medium @4xl:table-cell">
            Passages
          </th>
          {sortable("synced", "Last synced", "descending", "w-32")}
          <th scope="col" className="w-32 px-2 font-medium">
            Status
          </th>
        </tr>
      </thead>
      <tbody>
        {documents.map((document) => {
          const { Icon, label } = KINDS[document.kind];
          const open = openId === document.documentId;
          return (
            <tr
              key={document.documentId}
              // The title button is the keyboard route; the rest of the row is for the mouse.
              onClick={(event) => onOpen(document.documentId, event.currentTarget.querySelector("button")!)}
              className={`cursor-pointer border-b border-line align-top hover:bg-accent-wash ${open ? "bg-accent-wash" : ""}`}
            >
              <td className="px-2 py-3">
                <div className="flex gap-2.5">
                  <Icon aria-hidden className="mt-0.5 size-4 shrink-0 text-ink-muted" strokeWidth={1.75} />
                  <div className="min-w-0">
                    <button
                      type="button"
                      aria-haspopup="dialog"
                      aria-expanded={open}
                      className="block max-w-full rounded-sm text-left text-ui font-medium hover:underline"
                    >
                      {document.title}
                    </button>
                    <p className="truncate font-mono text-meta text-ink-muted" title={document.source}>
                      {document.source}
                    </p>
                    {document.status.state === "failed" && (
                      <p className="mt-1 text-ui text-danger">{document.status.reason}</p>
                    )}
                  </div>
                </div>
              </td>
              <td className="hidden px-2 py-3 text-ui @4xl:table-cell">{label}</td>
              <td className="hidden px-2 py-3 font-mono text-meta leading-5 @3xl:table-cell">
                {extent(document) ?? <span className="text-ink-muted">{missing(document)}</span>}
              </td>
              <td className="hidden px-2 py-3 text-right font-mono text-meta leading-5 @4xl:table-cell">
                {document.chunkCount ?? <span className="text-ink-muted">{missing(document)}</span>}
              </td>
              <td className="px-2 py-3 font-mono text-meta leading-5">
                {document.lastSyncedAt ? (
                  <>
                    {date(document.lastSyncedAt)}
                    {/* A sync that found the same text changes nothing, so say when it last did. */}
                    {changedEarlier(document) && (
                      <span className="block text-ink-muted">changed {date(document.updatedAt!)}</span>
                    )}
                  </>
                ) : (
                  <span className="text-ink-muted">{missing(document)}</span>
                )}
              </td>
              <td className="px-2 py-3">
                <StatusLabel status={document.status} />
              </td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}

function List({ documents, openId, onOpen }: Props) {
  return (
    <ul className="mt-3 border-t border-line @2xl:hidden">
      {documents.map((document) => {
        const { Icon, label } = KINDS[document.kind];
        return (
          <li key={document.documentId} className="border-b border-line">
            <button
              type="button"
              aria-haspopup="dialog"
              aria-expanded={openId === document.documentId}
              onClick={(event) => onOpen(document.documentId, event.currentTarget)}
              className="flex w-full gap-2.5 py-3 text-left"
            >
              <Icon aria-hidden className="mt-0.5 size-4 shrink-0 text-ink-muted" strokeWidth={1.75} />
              <span className="min-w-0 flex-1">
                <span className="flex flex-wrap items-start justify-between gap-x-3">
                  <span className="text-ui font-medium">{document.title}</span>
                  <StatusLabel status={document.status} />
                </span>
                <span className="mt-0.5 flex flex-wrap gap-x-3 font-mono text-meta text-ink-muted">
                  <span>{label}</span>
                  {extent(document) && <span>{extent(document)}</span>}
                  {document.lastSyncedAt && <span>synced {date(document.lastSyncedAt)}</span>}
                  {changedEarlier(document) && <span>changed {date(document.updatedAt!)}</span>}
                </span>
                {document.status.state === "failed" && (
                  <span className="mt-1 block text-ui text-danger">{document.status.reason}</span>
                )}
              </span>
            </button>
          </li>
        );
      })}
    </ul>
  );
}
