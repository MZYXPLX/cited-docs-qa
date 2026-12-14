// Invented people, access rules and connections for the Settings screen.
import type { AccessOverview, AnswerSettings, AnswerSettingsOverview, Connections, Person } from "../types";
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
  saved = { ...settings };
  return { ...saved };
}

const groups = [
  { groupId: "drivers", name: "Drivers" },
  { groupId: "managers", name: "Depot managers" },
  { groupId: "people", name: "People team" },
  { groupId: "it", name: "IT" },
];

const people: Person[] = [
  { personId: "sam", name: "Sam Okafor", groupIds: ["drivers"] },
  { personId: "priya", name: "Priya Nair", groupIds: ["drivers"] },
  { personId: "tom", name: "Tom Whitaker", groupIds: ["drivers"] },
  // A manager who still drives, so is in two groups.
  { personId: "elena", name: "Elena Marsh", groupIds: ["drivers", "managers"] },
  { personId: "dan", name: "Dan Holloway", groupIds: ["managers"] },
  { personId: "ruth", name: "Ruth Kamara", groupIds: ["people"] },
  { personId: "leo", name: "Leo Brandt", groupIds: ["people"] },
  { personId: "mei", name: "Mei Foster", groupIds: ["it"] },
  { personId: "omar", name: "Omar Haddad", groupIds: ["it"] },
];

const everyone = groups.map((group) => group.groupId);
const onTheRoad = ["drivers", "managers"];

/** Which groups can search each document. One that is not listed is open to none yet. */
const rules: Record<string, string[]> = {
  handbook: everyone,
  expenses: everyone,
  "it-security": everyone,
  "health-safety": everyone,
  "help-leave": everyone,
  "help-sickness": everyone,
  "help-driving": onTheRoad,
  "help-checks": onTheRoad,
  "help-winter": onTheRoad,
  induction: ["drivers", "managers", "people"],
  "service-desk": ["it"],
};

export function access(): AccessOverview {
  return structuredClone({
    groups,
    people,
    documents: listRecords()
      .filter((record) => record.status.state === "ready")
      .map(({ documentId, title, kind, source }) => ({
        documentId,
        title,
        kind,
        source,
        groupIds: rules[documentId] ?? [],
      })),
  });
}

/** Stands in for the database query, which will do this filtering itself. */
export function searchable(personId: string): string[] {
  const person = people.find((other) => other.personId === personId);
  if (!person) throw new Error(`No person with id ${personId}.`);
  return access()
    .documents.filter((document) => document.groupIds.some((groupId) => person.groupIds.includes(groupId)))
    .map((document) => document.documentId);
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
