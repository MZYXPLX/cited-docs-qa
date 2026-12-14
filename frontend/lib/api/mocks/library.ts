// The invented document library. It lives in memory, so reloading the page resets it.
import type { SyncResult, UploadUpdate } from "../client";
import type { DocumentChunk, DocumentKind, HelpCentreSource, LibraryDocument } from "../types";
import { findChunk, findDocument } from "./documents";

/** How long a new document stays in "processing". */
const PROCESSING_MS = 4000;
const SYNC_MS = 2500;
const UPLOAD_TICK_MS = 180;

const wait = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

const SYNCED = "2026-12-12T06:00:00Z";
const pages = (count: number) => ({ unit: "page", count }) as const;
const sections = (count: number) => ({ unit: "section", count }) as const;
const ready = { state: "ready" } as const;

const helpPage = (documentId: string, title: string, path: string) => ({
  documentId,
  title,
  kind: "help-page" as const,
  source: `help.corvale.example/${path}`,
  addedAt: "2026-10-19T09:00:00Z",
  lastSyncedAt: SYNCED,
  updatedAt: "2026-11-02T06:00:00Z" as string | null,
});

const records: LibraryDocument[] = [
  {
    ...findDocument("handbook"),
    extent: pages(38),
    chunkCount: 96,
    sizeBytes: 1_887_000,
    addedAt: "2026-10-05T09:00:00Z",
    lastSyncedAt: "2026-11-30T09:12:00Z",
    updatedAt: "2026-11-30T09:12:00Z",
    status: ready,
  },
  {
    ...findDocument("expenses"),
    extent: pages(8),
    chunkCount: 19,
    sizeBytes: 241_700,
    addedAt: "2026-10-05T09:00:00Z",
    lastSyncedAt: "2026-12-01T14:40:00Z",
    updatedAt: "2026-10-05T09:00:00Z",
    status: ready,
  },
  {
    ...findDocument("it-security"),
    extent: pages(11),
    chunkCount: 27,
    sizeBytes: 421_900,
    addedAt: "2026-10-05T09:00:00Z",
    lastSyncedAt: "2026-11-18T10:05:00Z",
    updatedAt: "2026-11-18T10:05:00Z",
    status: ready,
  },
  {
    documentId: "health-safety",
    title: "Health and Safety Policy",
    kind: "pdf",
    source: "health-and-safety-policy.pdf",
    extent: pages(22),
    chunkCount: 58,
    sizeBytes: 1_153_000,
    addedAt: "2026-10-12T11:30:00Z",
    lastSyncedAt: "2026-12-08T16:20:00Z",
    updatedAt: "2026-11-21T15:00:00Z",
    status: ready,
  },
  {
    ...helpPage("help-leave", "Booking annual leave", "leave/booking"),
    extent: sections(5),
    chunkCount: 6,
    sizeBytes: 9_200,
    status: ready,
  },
  {
    ...helpPage("help-driving", "Drivers’ hours and breaks", "drivers/hours"),
    extent: sections(4),
    chunkCount: 7,
    sizeBytes: 11_400,
    status: ready,
  },
  {
    ...helpPage("help-checks", "Vehicle defect checks", "drivers/vehicle-checks"),
    extent: sections(3),
    chunkCount: 5,
    sizeBytes: 7_300,
    status: ready,
  },
  {
    ...helpPage("help-sickness", "Reporting sickness", "leave/sickness"),
    extent: sections(3),
    chunkCount: 4,
    sizeBytes: 6_100,
    status: ready,
  },
  {
    ...helpPage("help-parking", "Depot parking", "depots/parking"),
    extent: null,
    chunkCount: null,
    sizeBytes: 5_800,
    lastSyncedAt: "2026-12-05T06:00:00Z",
    updatedAt: null,
    status: { state: "failed", reason: "The address returned “page not found” at the last sync." },
  },
  {
    documentId: "service-desk",
    title: "IT service desk runbook",
    kind: "markdown",
    source: "service-desk-runbook.md",
    extent: sections(14),
    chunkCount: 31,
    sizeBytes: 22_600,
    addedAt: "2026-11-09T13:15:00Z",
    lastSyncedAt: "2026-12-10T11:30:00Z",
    updatedAt: "2026-12-10T11:30:00Z",
    status: ready,
  },
  {
    documentId: "induction",
    title: "Driver induction checklist",
    kind: "markdown",
    source: "driver-induction.md",
    extent: sections(3),
    chunkCount: 4,
    sizeBytes: 4_300,
    addedAt: "2026-11-23T08:45:00Z",
    lastSyncedAt: "2026-11-23T08:45:00Z",
    updatedAt: "2026-11-23T08:45:00Z",
    status: ready,
  },
];

const source: HelpCentreSource = {
  sitemapUrl: "https://help.corvale.example/sitemap.xml",
  pagesFound: records.filter((record) => record.kind === "help-page").length,
  lastSyncedAt: SYNCED,
  syncEveryMinutes: null,
};

/** A chunk already used by the Ask screen. */
function known(chunkId: string): DocumentChunk {
  const { page, heading, text } = findChunk(chunkId);
  return { chunkId, page, heading, text };
}

const opening = (documentId: string, chunks: [page: number | null, heading: string, text: string][]) =>
  chunks.map(([page, heading, text], index) => ({
    chunkId: `${documentId}-opening-${index}`,
    page,
    heading,
    text,
  }));

const firstChunks: Record<string, DocumentChunk[]> = {
  handbook: opening("handbook", [
    [
      1,
      "1.1 Welcome",
      "This handbook sets out how we work at Corvale Freight: your hours, your leave, what we expect from each other and where to get help.",
    ],
    [
      2,
      "1.2 Who it applies to",
      "It applies to everyone employed by Corvale, including drivers, warehouse teams and office staff. Visitors and agency workers also follow the site rules in section 9.",
    ],
    [
      4,
      "2.1 Your first week",
      "On your first day you will be given a depot induction, a temporary badge until your staff pass is ready, and a named person to ask.",
    ],
  ]),
  expenses: [
    ...opening("expenses", [
      [1, "Purpose", "We pay back what you reasonably spend on company business, as long as you can show what it was for."],
    ]),
    known("expenses-scope"),
    known("expenses-receipts"),
  ],
  "it-security": [
    ...opening("it-security", [
      [1, "1.1 Purpose", "This policy protects company systems and the information we hold about customers, drivers and staff."],
      [
        2,
        "1.3 Your account",
        "Use a password of at least 12 characters that you do not use anywhere else, and turn on the second sign-in step when you are asked to.",
      ],
    ]),
    known("it-equipment"),
  ],
  "health-safety": opening("health-safety", [
    [
      1,
      "1 Our commitment",
      "Everyone should finish a shift as well as they started it. Stop any job you think is unsafe and tell your shift lead.",
    ],
    [
      3,
      "2.2 Reporting accidents",
      "Report every accident and near miss on the same shift, however small. Your shift lead records it in the accident book.",
    ],
    [
      5,
      "3.1 Protective clothing",
      "High-visibility clothing and safety footwear are required in the yard and the warehouse. The company provides both.",
    ],
  ]),
  "help-leave": [
    ...opening("help-leave", [
      [
        null,
        "Your balance",
        "Your remaining balance is shown on the Time off page of the people system. It updates overnight.",
      ],
      [
        null,
        "Making a request",
        "Request leave through the people system at least two weeks before the first day you want off.",
      ],
    ]),
    known("help-leave-carry"),
  ],
  "help-driving": [
    ...opening("help-driving", [
      [
        null,
        "Who these rules apply to",
        "These rules apply to anyone driving a company vehicle over 3.5 tonnes. Your tachograph records driving time and breaks.",
      ],
    ]),
    known("help-driving-breaks"),
    known("help-driving-passengers"),
  ],
  "help-checks": opening("help-checks", [
    [
      null,
      "Before you set off",
      "Walk round the vehicle before the first journey of the day. Check the tyres, lights, mirrors, brakes and load.",
    ],
    [null, "Recording defects", "Record each defect in the driver app, even if you fixed it yourself."],
    [
      null,
      "Unsafe vehicles",
      "Do not drive a vehicle with a defect that makes it unsafe. Report it to the transport office and ask for a replacement.",
    ],
  ]),
  "help-sickness": opening("help-sickness", [
    [null, "On the first day", "Phone your depot before your shift starts. A message to a colleague does not count."],
    [null, "Longer absences", "If you are off for more than seven days, send a fit note from a doctor."],
    [null, "Coming back", "Your manager will have a short return conversation with you on your first day back."],
  ]),
  "service-desk": opening("service-desk", [
    [
      null,
      "Opening a ticket",
      "Every request gets a ticket, including ones made by phone. Record the depot, the device and when the problem started.",
    ],
    [null, "Lost devices", "Lock the device first and ask questions second. Wipe it once the loss is confirmed."],
    [
      null,
      "Password resets",
      "Check who is asking before you reset a password. Call them back on the number held in the people system.",
    ],
  ]),
  induction: opening("induction", [
    [
      null,
      "What to bring",
      "Bring your driving licence, your driver qualification card and your digital tachograph card.",
    ],
    [null, "First morning", "Walk the yard, learn the one-way route and find the assembly point."],
    [null, "First drive", "Your first run is with an experienced driver, who signs off your walk-round check."],
  ]),
  "help-winter": opening("help-winter", [
    [null, "Before a cold shift", "Clear all glass and lights of ice before moving. Allow extra time for the walk-round check."],
    [
      null,
      "Snow and fog",
      "If the transport office cannot be sure a route is safe, the run is delayed or cancelled. You will not lose pay for waiting.",
    ],
  ]),
};

export function listRecords(): LibraryDocument[] {
  return structuredClone(records);
}

export function openingChunks(documentId: string): DocumentChunk[] {
  return firstChunks[documentId] ?? [];
}

/** Any invented chunk, whether an Ask source or a document's opening passage. */
export function anyChunk(chunkId: string): DocumentChunk & { documentTitle: string } {
  const opening = Object.entries(firstChunks).find(([, chunks]) => chunks.some((chunk) => chunk.chunkId === chunkId));
  const documentId = opening?.[0] ?? findChunk(chunkId).documentId;
  const chunk = opening?.[1].find((other) => other.chunkId === chunkId) ?? known(chunkId);
  return { ...chunk, documentTitle: records.find((record) => record.documentId === documentId)!.title };
}

export function currentSource(): HelpCentreSource {
  return { ...source };
}

/** Puts a document in the library as "processing", then marks it ready. */
function process(
  document: Omit<LibraryDocument, "extent" | "chunkCount" | "lastSyncedAt" | "updatedAt" | "status">,
  result: Pick<LibraryDocument, "extent" | "chunkCount">,
) {
  const record: LibraryDocument = {
    ...document,
    extent: null,
    chunkCount: null,
    lastSyncedAt: null,
    updatedAt: null,
    status: { state: "processing" },
  };
  const existing = records.findIndex((other) => other.documentId === record.documentId);
  if (existing === -1) records.push(record);
  else records[existing] = record;

  setTimeout(() => {
    const now = new Date().toISOString();
    Object.assign(record, result, { status: ready, lastSyncedAt: now, updatedAt: now });
  }, PROCESSING_MS);
}

export async function sync(): Promise<SyncResult> {
  await wait(SYNC_MS);
  const now = new Date().toISOString();
  for (const record of records) {
    if (record.kind === "help-page" && record.status.state === "ready") record.lastSyncedAt = now;
  }

  // The first sync finds one page that has been published since the last one.
  const found = !records.some((record) => record.documentId === "help-winter");
  if (found) {
    const { documentId, title, kind, source: address } = helpPage("help-winter", "Winter driving", "drivers/winter");
    process(
      { documentId, title, kind, source: address, sizeBytes: 5_100, addedAt: now },
      { extent: sections(2), chunkCount: 2 },
    );
    source.pagesFound += 1;
  }
  source.lastSyncedAt = now;
  return { source: currentSource(), newPages: found ? 1 : 0, removedPages: 0 };
}

const UPLOAD_KINDS: Record<string, DocumentKind> = {
  pdf: "pdf",
  md: "markdown",
  markdown: "markdown",
  html: "html",
  htm: "html",
};

let uploads = 0;

function titleFrom(fileName: string) {
  const words = fileName.replace(/\.[^.]+$/, "").replace(/[-_]+/g, " ").trim();
  return words ? words[0].toUpperCase() + words.slice(1) : fileName;
}

export async function uploadOne(file: File, index: number, onUpdate: (update: UploadUpdate) => void) {
  const kind = UPLOAD_KINDS[file.name.split(".").pop()?.toLowerCase() ?? ""];
  const reject = (reason: string, retryable: boolean) => onUpdate({ index, state: "failed", reason, retryable });

  if (!kind) return reject("Only PDF, Markdown and HTML files can be added.", false);
  if (file.size === 0) return reject("The file is empty.", false);

  // Bigger files and later files take a little longer, so the bars move at different rates.
  const ticks = 14 + index * 5 + Math.min(Math.round(file.size / 100_000), 20);
  for (let tick = 1; tick <= ticks; tick += 1) {
    await wait(UPLOAD_TICK_MS);
    onUpdate({ index, state: "uploading", progress: tick / ticks });
  }

  // Nothing is read here, so the file name stands in for "this PDF is only pictures".
  if (kind === "pdf" && /scan/i.test(file.name)) {
    return reject("Scanned PDF with no text layer. Run text recognition on it, then add it again.", true);
  }

  const existing = records.find((record) => record.source === file.name);
  const count = Math.max(1, Math.round(file.size / (kind === "pdf" ? 40_000 : 1_500)));
  uploads += 1;
  process(
    {
      documentId: existing?.documentId ?? `upload-${uploads}`,
      title: existing?.title ?? titleFrom(file.name),
      kind,
      source: file.name,
      sizeBytes: file.size,
      addedAt: existing?.addedAt ?? new Date().toISOString(),
    },
    { extent: kind === "pdf" ? pages(count) : sections(count), chunkCount: count * 2 },
  );
  onUpdate({ index, state: "done" });
}
