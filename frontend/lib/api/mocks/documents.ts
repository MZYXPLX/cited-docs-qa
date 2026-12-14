// Invented data for a fictional logistics company. Nothing here is real.
import { NotFoundError } from "../errors";
import type { DocumentSummary, Passage } from "../types";

export const organisation = "Corvale Freight";

export const documents: DocumentSummary[] = [
  {
    documentId: "handbook",
    title: "Employee Handbook",
    kind: "pdf",
    source: "employee-handbook.pdf",
  },
  {
    documentId: "expenses",
    title: "Expenses Policy",
    kind: "pdf",
    source: "expenses-policy.pdf",
  },
  {
    documentId: "it-security",
    title: "IT Security Policy",
    kind: "pdf",
    source: "it-security-policy.pdf",
  },
  {
    documentId: "help-leave",
    title: "Booking annual leave",
    kind: "help-page",
    source: "help.corvale.example/leave/booking",
  },
  {
    documentId: "help-driving",
    title: "Drivers’ hours and breaks",
    kind: "help-page",
    source: "help.corvale.example/drivers/hours",
  },
];

export interface Chunk {
  chunkId: string;
  documentId: string;
  page: number | null;
  heading: string | null;
  before: string;
  text: string;
  after: string;
}

export const chunks: Chunk[] = [
  {
    chunkId: "handbook-leave",
    documentId: "handbook",
    page: 14,
    heading: "4.2 Annual leave",
    before:
      "Full-time employees receive 25 days of paid annual leave a year, plus public holidays. The leave year runs from 1 April to 31 March. Part-time employees receive the same allowance in proportion to the days they work.",
    text: "Unused leave does not roll over on its own. You may carry up to five unused days into the next leave year if your line manager agrees in writing before 31 March. Days you do not carry over are lost, and unused leave is not paid out except when you leave the company.",
    after:
      "Request leave through the people system at least two weeks before the first day you want off. From 15 November to 31 December, depots may limit how many people are away at once.",
  },
  {
    chunkId: "handbook-screens",
    documentId: "handbook",
    page: 24,
    heading: "7.3 Screen work and comfort",
    before:
      "Look away from your screen for a short while every hour, and tell your manager if you have headaches or sore wrists.",
    text: "If you use a screen for most of the day, you can ask for a workstation assessment. The assessor checks your chair, screen height and lighting, and records any changes needed.",
    after: "Assessments are booked through the People team and usually take about twenty minutes.",
  },
  {
    chunkId: "handbook-visitors",
    documentId: "handbook",
    page: 31,
    heading: "9.1 Visitors",
    before: "Depots are working sites with moving vehicles. The rules below apply at every Corvale site.",
    text: "All visitors must sign in at the gatehouse, wear a visitor badge and stay with their host. Children under 16 may not enter the yard or the warehouse.",
    after: "Delivery drivers from other firms follow the separate site induction shown at the gatehouse.",
  },
  {
    chunkId: "expenses-scope",
    documentId: "expenses",
    page: 2,
    heading: "1.1 What this policy covers",
    before: "This policy applies to employees and agency staff who spend their own money on company business.",
    text: "This policy covers money you spend while travelling or working away for the company. Equipment for your usual place of work is not covered here and follows the purchasing process.",
    after: "Ask your manager before spending anything you are unsure you can claim back.",
  },
  {
    chunkId: "expenses-receipts",
    documentId: "expenses",
    page: 3,
    heading: "2.3 Receipts",
    before: "Submit claims through the finance system within 30 days of spending the money.",
    text: "Keep an itemised receipt for every claim. A card slip on its own is not enough, and claims over £5 without a receipt are returned unpaid.",
    after: "Claims are paid with the next monthly salary once your manager has approved them.",
  },
  {
    chunkId: "expenses-meals",
    documentId: "expenses",
    page: 4,
    heading: "3.1 Meals away from home",
    before: "Claim only what you have actually spent, up to the limits below. The limits include service and tax.",
    text: "When work keeps you away from home overnight, you can claim up to £25 for an evening meal and up to £10 for breakfast if it is not included in the room rate. Lunch is not claimable on trips within the UK. Alcohol cannot be claimed.",
    after: "Book hotels through the company travel account. The nightly limit is £95 outside London and £140 in London.",
  },
  {
    chunkId: "it-equipment",
    documentId: "it-security",
    page: 3,
    heading: "2.1 Company equipment",
    before: "Equipment issued to you remains the property of the company and must be returned when you leave.",
    text: "Laptops, phones and monitors are ordered by the IT service desk. Do not buy hardware yourself and claim it back without written approval from IT.",
    after: "Personal devices may not be connected to the depot network without the same approval.",
  },
  {
    chunkId: "it-lost-device",
    documentId: "it-security",
    page: 6,
    heading: "5.3 Lost or stolen devices",
    before:
      "Company phones and laptops must be locked with a PIN or password, and set to lock after five minutes without use.",
    text: "If a company phone or laptop is lost or stolen, report it to the IT service desk within one hour of noticing, at any time of day. IT will lock the device and wipe it remotely. If it was stolen, also report the theft to the police and send IT the crime reference number.",
    after: "Do not try to recover a stolen device yourself. A replacement is issued once the loss has been logged.",
  },
  {
    chunkId: "help-leave-carry",
    documentId: "help-leave",
    page: null,
    heading: "Carrying days over",
    before: "Your remaining balance is shown on the Time off page of the people system. It updates overnight.",
    text: "Carried-over days must be used by 30 June. Any carried days still unused on 1 July are removed from your balance. The system takes leave from your carried days first.",
    after: "If a request is declined, your manager should give a reason and suggest other dates.",
  },
  {
    chunkId: "help-driving-breaks",
    documentId: "help-driving",
    page: null,
    heading: "Breaks while driving",
    before:
      "These rules apply to anyone driving a company vehicle over 3.5 tonnes. Your tachograph records driving time and breaks.",
    text: "After four and a half hours of driving you must take a break of at least 45 minutes. You can split it into a 15 minute break followed by a 30 minute break, in that order. Waiting at a loading bay does not count as a break if you are expected to stay with the vehicle.",
    after: "Daily driving is limited to nine hours, which may be extended to ten hours no more than twice a week.",
  },
  {
    chunkId: "help-driving-passengers",
    documentId: "help-driving",
    page: null,
    heading: "Passengers in the cab",
    before: "Keep the cab clear of loose items that could move under braking.",
    text: "Only company employees may travel in a company vehicle, unless your depot manager has approved a passenger in writing.",
    after: "An approved passenger must wear a seat belt and high-visibility clothing on site.",
  },
];

export function findChunk(chunkId: string): Chunk {
  const chunk = chunks.find((c) => c.chunkId === chunkId);
  if (!chunk) throw new NotFoundError(`No passage with id ${chunkId}.`);
  return chunk;
}

export function findDocument(documentId: string): DocumentSummary {
  const document = documents.find((d) => d.documentId === documentId);
  if (!document) throw new Error(`No document with id ${documentId}.`);
  return document;
}

/** Builds a passage and fails loudly if the quote is not word for word in the chunk. */
export function quoteFrom(chunkId: string, quote: string): Passage {
  const chunk = findChunk(chunkId);
  const startOffset = chunk.text.indexOf(quote);
  if (startOffset === -1) throw new Error(`Quote not found in ${chunkId}: ${quote}`);
  return {
    chunkId,
    documentId: chunk.documentId,
    documentTitle: findDocument(chunk.documentId).title,
    page: chunk.page,
    heading: chunk.heading,
    quote,
    startOffset,
    endOffset: startOffset + quote.length,
  };
}
