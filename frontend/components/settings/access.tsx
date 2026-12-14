"use client";

import { Check, TriangleAlert } from "lucide-react";
import { useCallback, useState } from "react";
import { count } from "@/components/ask/format";
import { message } from "@/components/documents/format";
import { KINDS } from "@/components/documents/kind";
import { useDemoPerson } from "@/components/shell/demo-person";
import {
  getAccess,
  getSearchableDocuments,
  setDocumentGroups,
  type AccessDocument,
  type AccessGroup,
  type AccessOverview,
  type Person,
} from "@/lib/api";
import { Pending } from "./pending";
import { useLoad } from "./use-load";

const EVERYONE = "everyone";

const names = (ids: string[], groups: AccessGroup[]) =>
  groups.filter((group) => ids.includes(group.groupId)).map((group) => group.name);

/** "Drivers", "Drivers and IT", "Everyone, Drivers and IT". */
function inWords(items: string[]) {
  return items.length < 2 ? items.join("") : `${items.slice(0, -1).join(", ")} and ${items.at(-1)}`;
}

/** Who can read a document, in words. */
function who(document: AccessDocument, groups: AccessGroup[]) {
  if (document.groupIds.length === 0) return "No group, so no one can read it";
  if (document.groupIds.includes(EVERYONE)) return "Everyone";
  return inWords(names(document.groupIds, groups));
}

type Change =
  | { state: "idle" }
  | { state: "saving"; documentId: string }
  | { state: "saved"; document: AccessDocument }
  | { state: "failed"; title: string; reason: string };

/** `locked` turns group editing off for everyone, as the public demo does. */
export function Access({ locked }: { locked: boolean }) {
  const { person } = useDemoPerson();
  const { data, setData, error, retry } = useLoad(getAccess);
  const [change, setChange] = useState<Change>({ state: "idle" });
  /** Counts saved changes, so that "View as" asks again. */
  const [revision, setRevision] = useState(0);
  const admin = person?.isAdmin === true;
  const editing = admin && !locked;

  async function toggle(document: AccessDocument, groupId: string) {
    if (!data || change.state === "saving") return;
    const wanted = document.groupIds.includes(groupId)
      ? document.groupIds.filter((id) => id !== groupId)
      : data.groups.map((group) => group.groupId).filter((id) => id === groupId || document.groupIds.includes(id));
    setChange({ state: "saving", documentId: document.documentId });
    try {
      const saved = await setDocumentGroups(document.documentId, wanted);
      setData({
        ...data,
        documents: data.documents.map((other) => (other.documentId === saved.documentId ? saved : other)),
      });
      setChange({ state: "saved", document: saved });
      setRevision((n) => n + 1);
    } catch (reason) {
      setChange({ state: "failed", title: document.title, reason: message(reason) });
    }
  }

  return (
    <section aria-labelledby="access" className="mt-12">
      <h2 id="access" className="text-question font-semibold">
        Access
      </h2>
      <p className="mt-1 max-w-prose text-ui text-ink-muted">
        A person can read a document only if they share a group with it. Everyone is in the Everyone group,
        and new documents join it. The search itself leaves out what a person cannot read, so a hidden
        document is never retrieved, quoted or suggested.
      </p>
      {data ? (
        <>
          <Groups access={data} />
          <Visibility
            access={data}
            onToggle={editing ? toggle : undefined}
            saving={change.state === "saving" ? change.documentId : null}
          />
          {editing ? (
            <p role="status" className="mt-3 text-ui">
              <ChangeNote change={change} groups={data.groups} />
            </p>
          ) : (
            !admin && person && <Yours person={person} access={data} locked={locked} />
          )}
          {admin && <ViewAs access={data} revision={revision} />}
        </>
      ) : (
        <Pending what="the access rules" error={error} onRetry={retry} />
      )}
    </section>
  );
}

function ChangeNote({ change, groups }: { change: Change; groups: AccessGroup[] }) {
  if (change.state === "saving") return <span className="sr-only">Saving</span>;
  if (change.state === "failed") {
    return (
      <span className="inline-flex items-center gap-1.5 text-danger">
        <TriangleAlert aria-hidden className="size-4 shrink-0" strokeWidth={1.75} />
        {change.title} was not changed. {change.reason}
      </span>
    );
  }
  if (change.state === "saved") {
    const { document } = change;
    return document.groupIds.length === 0 ? (
      <span className="inline-flex items-center gap-1.5 text-danger">
        <TriangleAlert aria-hidden className="size-4 shrink-0" strokeWidth={1.75} />
        Saved. {document.title} has no group, so no one can read it.
      </span>
    ) : (
      <span className="inline-flex items-center gap-1.5">
        <Check aria-hidden className="size-4 shrink-0 text-accent" strokeWidth={1.75} />
        Saved. {who(document, groups)} can read {document.title}.
      </span>
    );
  }
  return <span className="text-ink-muted">Tick a box to let a group read a document. Each change is saved at once.</span>;
}

interface YoursProps {
  person: Person;
  access: AccessOverview;
  /** Then no one can change the groups, so the administrator is not mentioned. */
  locked: boolean;
}

function Yours({ person, access: { groups, documents }, locked }: YoursProps) {
  return (
    <p className="mt-3 max-w-prose text-ui text-ink-muted">
      As {person.name}, in {inWords(names(person.groupIds, groups))}, you can read{" "}
      {count(documents.length, "document")}.{!locked && " Only an administrator can change who reads what."}
    </p>
  );
}

function Groups({ access: { groups, people } }: { access: AccessOverview }) {
  return (
    <div className="mt-6">
      <h3 className="text-ui font-semibold">Groups</h3>
      {/* One ruled block, like the headline numbers: the gaps let the line colour through. */}
      <ul className="mt-2 grid grid-cols-2 gap-px overflow-hidden rounded-md border border-line bg-line @3xl:grid-cols-5">
        {groups.map((group) => {
          const members = people.filter((person) => person.groupIds.includes(group.groupId));
          return (
            <li key={group.groupId} className="bg-surface p-4 last:odd:col-span-2 @3xl:last:odd:col-span-1">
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

interface VisibilityProps {
  access: AccessOverview;
  /** Given for the administrator, who can change each document's groups. */
  onToggle?: (document: AccessDocument, groupId: string) => void;
  /** The document being saved, whose boxes wait. */
  saving: string | null;
}

/** A grid of ticks, or on a narrow screen each document with its groups under it. */
function Visibility({ access: { groups, documents }, onToggle, saving }: VisibilityProps) {
  function cell(document: AccessDocument, group: AccessGroup, labelled: boolean) {
    const can = document.groupIds.includes(group.groupId);
    if (onToggle) {
      return (
        <label className={`inline-flex cursor-pointer items-center gap-2 ${labelled ? "" : "justify-center"}`}>
          <input
            type="checkbox"
            checked={can}
            disabled={saving !== null}
            onChange={() => onToggle(document, group.groupId)}
            aria-label={labelled ? undefined : `${group.name} can read ${document.title}`}
            className="size-4 cursor-pointer accent-accent disabled:cursor-default"
          />
          {labelled && <span className="text-ui">{group.name}</span>}
        </label>
      );
    }
    return can ? (
      <>
        <Check aria-hidden className="mx-auto size-4 text-accent" strokeWidth={2.25} />
        <span className="sr-only">Can read</span>
      </>
    ) : (
      <>
        <span aria-hidden className="mx-auto block h-px w-2 bg-line-strong" />
        <span className="sr-only">Cannot read</span>
      </>
    );
  }

  const unread = (document: AccessDocument) =>
    document.groupIds.length === 0 && (
      <span className="mt-0.5 flex items-center gap-1.5 font-mono text-meta font-normal text-danger">
        <TriangleAlert aria-hidden className="size-3.5 shrink-0" strokeWidth={1.75} />
        No one can read this
      </span>
    );

  return (
    <div className="mt-8">
      <h3 className="text-ui font-semibold">Who can read each document</h3>
      {documents.length === 0 && <p className="mt-2 text-ui text-ink-muted">No documents have been read yet.</p>}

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
            <tr
              key={document.documentId}
              aria-busy={saving === document.documentId}
              className={`border-b border-line ${saving === document.documentId ? "opacity-60" : ""}`}
            >
              <th scope="row" className="px-2 py-2.5 text-ui font-medium">
                {document.title}
                {unread(document)}
              </th>
              {groups.map((group) => (
                <td key={group.groupId} className="px-2 py-2.5 text-center">
                  {cell(document, group, false)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>

      <ul className="mt-2 border-t border-line @2xl:hidden">
        {documents.map((document) => (
          <li
            key={document.documentId}
            aria-busy={saving === document.documentId}
            className={`border-b border-line py-2.5 ${saving === document.documentId ? "opacity-60" : ""}`}
          >
            <p className="text-ui font-medium">{document.title}</p>
            {onToggle ? (
              <fieldset className="mt-1.5">
                <legend className="sr-only">Groups that can read {document.title}</legend>
                <div className="flex flex-wrap gap-x-4 gap-y-1.5">
                  {groups.map((group) => (
                    <span key={group.groupId}>{cell(document, group, true)}</span>
                  ))}
                </div>
                {unread(document)}
              </fieldset>
            ) : (
              <p className="font-mono text-meta text-ink-muted">{who(document, groups)}</p>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}

function ViewAs({ access: { groups, people, documents }, revision }: { access: AccessOverview; revision: number }) {
  const [personId, setPersonId] = useState(() => (people.find((person) => !person.isAdmin) ?? people[0]).personId);
  const load = useCallback(
    () => getSearchableDocuments(personId).then((documentIds) => ({ personId, documentIds })),
    // `revision` asks again after a change of groups.
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [personId, revision],
  );
  const { data, error, retry } = useLoad(load);

  // The last person's lists stay in place, faded, while another's load.
  const shown: Person = people.find((person) => person.personId === data?.personId) ?? people[0];
  const current = data?.personId === personId;
  const can = documents.filter((document) => data?.documentIds.includes(document.documentId));
  const cannot = documents.filter((document) => !data?.documentIds.includes(document.documentId));

  return (
    <div className="mt-10">
      <h3 className="text-ui font-semibold">
        <label htmlFor="view-as">View as</label>
      </h3>
      <p className="mt-1 text-ui text-ink-muted">What another person&rsquo;s search would draw on, without switching to them.</p>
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
            {shown.name} ({inWords(names(shown.groupIds, groups))}) can search {can.length} of{" "}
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
