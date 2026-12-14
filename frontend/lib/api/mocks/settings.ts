// Invented people, access rules and connections for the Settings screen. They follow the
// demo people the API seeds, so switching between mocks and the API changes no screen.
import { chosenPersonId } from "../person";
import type {
  AccessDocument,
  AccessOverview,
  AnswerSettings,
  AnswerSettingsOverview,
  Connections,
  DemoPeople,
  Person,
} from "../types";
import { listRecords } from "./library";
import { ANSWER_MODEL, LARGE_MODEL } from "./models";

/** Kept in memory, so reloading the page puts the defaults back. */
let saved: AnswerSettings = { model: ANSWER_MODEL, confidenceThreshold: 0.35, topK: 5 };

export function answerSettings(): AnswerSettingsOverview {
  return {
    settings: { ...saved },
    models: [
      { modelId: ANSWER_MODEL, name: "Claude Haiku 5.5", note: "The default. Quicker and cheaper." },
      {
        modelId: LARGE_MODEL,
        name: "Claude Sonnet 5.5",
        note: "A larger model: slower, and costs more for each question.",
      },
    ],
  };
}

export function storeSettings(settings: AnswerSettings): AnswerSettings {
  administratorOnly();
  saved = { ...settings };
  return { ...saved };
}

const EVERYONE = "everyone";
const DEFAULT_PERSON = "sam";

const groups = [
  { groupId: EVERYONE, name: "Everyone" },
  { groupId: "drivers", name: "Drivers" },
  { groupId: "managers", name: "Depot managers" },
  { groupId: "people", name: "People team" },
  { groupId: "it", name: "IT" },
];

const allGroups = groups.map((group) => group.groupId);

/** In name order, as the API lists them. */
const people: Person[] = [
  // A manager who still drives, so is in three groups.
  { personId: "elena", name: "Elena Marsh", groupIds: [EVERYONE, "drivers", "managers"], isAdmin: false },
  { personId: "mei", name: "Mei Foster", groupIds: allGroups, isAdmin: true },
  { personId: "ruth", name: "Ruth Kamara", groupIds: [EVERYONE, "people"], isAdmin: false },
  { personId: "sam", name: "Sam Okafor", groupIds: [EVERYONE, "drivers"], isAdmin: false },
  { personId: "tom", name: "Tom Whitaker", groupIds: [EVERYONE], isAdmin: false },
];

const onTheRoad = ["drivers", "managers"];

/** Which groups can read each document. One that is not listed joins Everyone, as on the API. */
const rules: Record<string, string[]> = {
  "help-driving": onTheRoad,
  "help-checks": onTheRoad,
  "help-winter": onTheRoad,
  induction: ["drivers", "managers", "people"],
  "service-desk": ["it"],
};

const groupsOf = (documentId: string) => rules[documentId] ?? [EVERYONE];

export function demoPeople(): DemoPeople {
  return structuredClone({ people, groups, defaultPersonId: DEFAULT_PERSON });
}

function asking(): Person {
  const personId = chosenPersonId() ?? DEFAULT_PERSON;
  return people.find((person) => person.personId === personId) ?? people.find((p) => p.personId === DEFAULT_PERSON)!;
}

function administratorOnly() {
  const person = asking();
  if (!person.isAdmin) {
    throw new Error(`Only an administrator can change this. You are viewing as ${person.name}.`);
  }
}

const readable = (person: Person, documentId: string) =>
  groupsOf(documentId).some((groupId) => person.groupIds.includes(groupId));

function accessDocuments(person: Person): AccessDocument[] {
  return listRecords()
    .filter((record) => record.status.state === "ready")
    .filter((record) => person.isAdmin || readable(person, record.documentId))
    .map(({ documentId, title, kind, source }) => ({ documentId, title, kind, source, groupIds: groupsOf(documentId) }));
}

export function access(): AccessOverview {
  return structuredClone({ groups, people, documents: accessDocuments(asking()) });
}

export function storeDocumentGroups(documentId: string, groupIds: string[]): AccessDocument {
  administratorOnly();
  const unknown = groupIds.find((groupId) => !allGroups.includes(groupId));
  if (unknown) throw new Error(`There is no group '${unknown}'.`);
  rules[documentId] = [...new Set(groupIds)].sort(
    (a, b) => allGroups.indexOf(a) - allGroups.indexOf(b),
  );
  const document = accessDocuments(asking()).find((other) => other.documentId === documentId);
  if (!document) throw new Error("No such document.");
  return structuredClone(document);
}

/** Stands in for the database query, which does this filtering itself. */
export function searchable(personId: string): string[] {
  const person = people.find((other) => other.personId === personId);
  if (!person) throw new Error(`No person with id ${personId}.`);
  return accessDocuments({ ...person, isAdmin: false }).map((document) => document.documentId);
}

/** Whether the person the page asks as may read this document. */
export function canRead(documentId: string): boolean {
  return readable(asking(), documentId);
}

export function connections(): Connections {
  return {
    slack: { connected: false },
    keys: [
      { variable: "ANTHROPIC_API_KEY", service: "Claude, for answers", isSet: true },
      { variable: "VOYAGE_API_KEY", service: "Voyage, for search", isSet: true },
      { variable: "SLACK_BOT_TOKEN", service: "Slack bot", isSet: false },
      { variable: "SLACK_APP_TOKEN", service: "Slack connection", isSet: false },
    ],
  };
}
