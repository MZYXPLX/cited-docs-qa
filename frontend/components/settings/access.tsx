"use client";

import { Check } from "lucide-react";
import { useCallback, useState } from "react";
import { count } from "@/components/ask/format";
import { KINDS } from "@/components/documents/kind";
import {
  getAccess,
  getSearchableDocuments,
  usingSampleData,
  type AccessDocument,
  type AccessGroup,
  type AccessOverview,
  type Person,
} from "@/lib/api";
import { Pending } from "./pending";
import { useLoad } from "./use-load";

const names = (ids: string[], groups: AccessGroup[]) =>
  groups.filter((group) => ids.includes(group.groupId)).map((group) => group.name);

/** "Everyone", the group names, or "No group yet". */
function who(document: AccessDocument, groups: AccessGroup[]) {
  if (document.groupIds.length === 0) return "No group yet";
  if (groups.every((group) => document.groupIds.includes(group.groupId))) return "Everyone";
  return names(document.groupIds, groups).join(", ");
}

export function Access() {
  const { data, error, retry } = useLoad(getAccess);

  return (
    <section aria-labelledby="access" className="mt-12">
      <h2 id="access" className="text-question font-semibold">
        Access
      </h2>
      <p className="mt-1 max-w-prose text-ui text-ink-muted">
        {usingSampleData
          ? "A preview, not yet enforced. The filter runs inside the database query, so a hidden document is never retrieved."
          : "Not enforced yet: everyone can search every document. These groups are placeholders."}
      </p>
      {data ? (
        <>
          <Groups access={data} />
          <Visibility access={data} />
          {data.people.length > 0 && <ViewAs access={data} />}
        </>
      ) : (
        <Pending what="the access rules" error={error} onRetry={retry} />
      )}
    </section>
  );
}

function Groups({ access: { groups, people } }: { access: AccessOverview }) {
  return (
    <div className="mt-6">
      <h3 className="text-ui font-semibold">Groups</h3>
      {/* One ruled block, like the headline numbers: the gaps let the line colour through. */}
      <ul className="mt-2 grid grid-cols-2 gap-px overflow-hidden rounded-md border border-line bg-line @3xl:grid-cols-4">
        {groups.map((group) => {
          const members = people.filter((person) => person.groupIds.includes(group.groupId));
          return (
            <li key={group.groupId} className="bg-surface p-4">
              <p className="text-ui font-medium">{group.name}</p>
              <p className="font-mono text-meta text-ink-muted">{count(members.length, "member")}</p>
              <ul className="mt-2 text-ui">
                {members.map((person) => (
                  <li key={person.personId}>{person.name}</li>
                ))}
              </ul>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

/** A grid of ticks, or on a narrow screen each document with its groups under it. */
function Visibility({ access: { groups, documents } }: { access: AccessOverview }) {
  return (
    <div className="mt-8">
      <h3 className="text-ui font-semibold">What each group can see</h3>

      <table className="mt-2 hidden w-full table-fixed border-collapse text-left @2xl:table">
        <thead className="border-b border-line-strong align-bottom text-meta text-ink-muted">
          <tr>
            <th scope="col" className="px-2 py-2 font-medium">
              Document
            </th>
            {groups.map((group) => (
              <th key={group.groupId} scope="col" className="w-28 px-2 py-2 text-center font-medium">
                {group.name}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {documents.map((document) => (
            <tr key={document.documentId} className="border-b border-line">
              <th scope="row" className="px-2 py-2.5 text-ui font-medium">
                {document.title}
              </th>
              {groups.map((group) => (
                <td key={group.groupId} className="px-2 py-2.5">
                  {document.groupIds.includes(group.groupId) ? (
                    <>
                      <Check aria-hidden className="mx-auto size-4 text-accent" strokeWidth={2.25} />
                      <span className="sr-only">Can see</span>
                    </>
                  ) : (
                    <>
                      <span aria-hidden className="mx-auto block h-px w-2 bg-line-strong" />
                      <span className="sr-only">Cannot see</span>
                    </>
                  )}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>

      <ul className="mt-2 border-t border-line @2xl:hidden">
        {documents.map((document) => (
          <li key={document.documentId} className="border-b border-line py-2.5">
            <p className="text-ui font-medium">{document.title}</p>
            <p className="font-mono text-meta text-ink-muted">{who(document, groups)}</p>
          </li>
        ))}
      </ul>
    </div>
  );
}

function ViewAs({ access: { groups, people, documents } }: { access: AccessOverview }) {
  const [personId, setPersonId] = useState(people[0].personId);
  const load = useCallback(
    () => getSearchableDocuments(personId).then((documentIds) => ({ personId, documentIds })),
    [personId],
  );
  const { data, error, retry } = useLoad(load);

  // The last person's lists stay in place, faded, while another's load.
  const shown: Person = people.find((person) => person.personId === data?.personId) ?? people[0];
  const current = data?.personId === personId;
  const can = documents.filter((document) => data?.documentIds.includes(document.documentId));
  const cannot = documents.filter((document) => !data?.documentIds.includes(document.documentId));

  return (
    <div className="mt-8">
      <h3 className="text-ui font-semibold">
        <label htmlFor="view-as">View as</label>
      </h3>
      <select
        id="view-as"
        value={personId}
        onChange={(event) => setPersonId(event.target.value)}
        className="mt-2 h-9 w-full max-w-xs rounded-md border border-line-strong bg-surface px-2 text-ui"
      >
        {people.map((person) => (
          <option key={person.personId} value={person.personId}>
            {person.name}
          </option>
        ))}
      </select>

      {error ? (
        <Pending what="what this person can search" error={error} onRetry={retry} />
      ) : data ? (
        <div className={current ? "" : "opacity-60"}>
          <p role="status" className="mt-3 text-body">
            {shown.name} ({names(shown.groupIds, groups).join(" and ")}) can search {can.length} of{" "}
            {count(documents.length, "document")}.
          </p>
          <div className="mt-3 grid gap-6 @2xl:grid-cols-2 @2xl:gap-4">
            <Searchable title="Can search" documents={can} empty="Nothing yet." />
            <Searchable
              title="Cannot see"
              documents={cannot}
              empty="Nothing is hidden from this person."
              note={(document) => (document.groupIds.length === 0 ? who(document, groups) : `${who(document, groups)} only`)}
            />
          </div>
        </div>
      ) : (
        <Pending what="what this person can search" error={null} onRetry={retry} />
      )}
    </div>
  );
}

interface SearchableProps {
  title: string;
  documents: AccessDocument[];
  empty: string;
  /** Given for hidden documents, to say who can see each. */
  note?: (document: AccessDocument) => string;
}

function Searchable({ title, documents, empty, note }: SearchableProps) {
  return (
    <div>
      <h4 className="border-b border-line-strong pb-2 text-ui font-medium">
        {title} <span className="font-mono text-meta text-ink-muted">{documents.length}</span>
      </h4>
      {documents.length === 0 ? (
        <p className="py-2.5 text-ui text-ink-muted">{empty}</p>
      ) : (
        <ul>
          {documents.map((document) => {
            const { Icon } = KINDS[document.kind];
            return (
              <li key={document.documentId} className="flex gap-2.5 border-b border-line py-2.5">
                <Icon aria-hidden className="mt-0.5 size-4 shrink-0 text-ink-muted" strokeWidth={1.75} />
                <span className="min-w-0 text-ui">
                  <span className={note ? "text-ink-muted" : ""}>{document.title}</span>
                  {note && <span className="block font-mono text-meta text-ink-muted">{note(document)}</span>}
                </span>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
