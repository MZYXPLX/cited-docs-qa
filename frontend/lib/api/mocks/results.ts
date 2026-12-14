// Prepared results for the example questions: four answers and two "I don't know".
import type { AskResult } from "../types";
import { quoteFrom } from "./documents";
import { tokens, traceSummary } from "./models";

export interface PreparedResult {
  id: string;
  result: AskResult;
}

export const preparedResults: PreparedResult[] = [
  {
    id: "carry-over",
    result: {
      status: "answered",
      question: { text: "How many days of annual leave can I carry into next year?" },
      sentences: [
        {
          text: "You can carry up to five unused days into the next leave year, if your line manager agrees in writing before 31 March.",
          markers: [1],
        },
        {
          text: "Any other unused days are lost, and they are only paid out if you are leaving the company.",
          markers: [1],
        },
        { text: "Carried days must be used by 30 June.", markers: [2] },
      ],
      citations: [
        {
          marker: 1,
          ...quoteFrom(
            "handbook-leave",
            "You may carry up to five unused days into the next leave year if your line manager agrees in writing before 31 March. Days you do not carry over are lost, and unused leave is not paid out except when you leave the company.",
          ),
        },
        {
          marker: 2,
          ...quoteFrom(
            "help-leave-carry",
            "Carried-over days must be used by 30 June. Any carried days still unused on 1 July are removed from your balance.",
          ),
        },
      ],
      trace: traceSummary(tokens(16, 2180, 132), { embed: 90, retrieve: 45, generate: 1010, check: 25 }),
    },
  },
  {
    id: "meals",
    result: {
      status: "answered",
      question: { text: "What can I claim for meals when I’m away overnight?" },
      sentences: [
        {
          text: "You can claim up to £25 for an evening meal, and up to £10 for breakfast if your room rate does not include it.",
          markers: [1],
        },
        {
          text: "Lunch cannot be claimed on trips within the UK, and alcohol cannot be claimed at all.",
          markers: [1],
        },
        {
          text: "Keep an itemised receipt, because a card slip on its own is not accepted.",
          markers: [2],
        },
      ],
      citations: [
        {
          marker: 1,
          ...quoteFrom(
            "expenses-meals",
            "you can claim up to £25 for an evening meal and up to £10 for breakfast if it is not included in the room rate. Lunch is not claimable on trips within the UK. Alcohol cannot be claimed.",
          ),
        },
        {
          marker: 2,
          ...quoteFrom(
            "expenses-receipts",
            "Keep an itemised receipt for every claim. A card slip on its own is not enough",
          ),
        },
      ],
      trace: traceSummary(tokens(14, 2040, 118), { embed: 85, retrieve: 40, generate: 930, check: 20 }),
    },
  },
  {
    id: "lost-phone",
    result: {
      status: "answered",
      question: { text: "What should I do if I lose my work phone?" },
      sentences: [
        {
          text: "Report it to the IT service desk within an hour of noticing, whatever the time of day.",
          markers: [1],
        },
        { text: "IT will then lock the phone and wipe it remotely.", markers: [1] },
        {
          text: "If it was stolen, report it to the police as well and send IT the crime reference number.",
          markers: [1],
        },
      ],
      citations: [
        {
          marker: 1,
          ...quoteFrom(
            "it-lost-device",
            "report it to the IT service desk within one hour of noticing, at any time of day. IT will lock the device and wipe it remotely. If it was stolen, also report the theft to the police and send IT the crime reference number.",
          ),
        },
      ],
      trace: traceSummary(tokens(11, 1710, 96), { embed: 80, retrieve: 35, generate: 870, check: 20 }),
    },
  },
  {
    id: "driver-break",
    result: {
      status: "answered",
      question: { text: "How long a break do I need after four and a half hours of driving?" },
      sentences: [
        { text: "You must take a break of at least 45 minutes.", markers: [1] },
        { text: "You can split it into 15 minutes followed by 30 minutes, but only in that order.", markers: [1] },
        {
          text: "Waiting at a loading bay does not count if you are expected to stay with the vehicle.",
          markers: [1],
        },
      ],
      citations: [
        {
          marker: 1,
          ...quoteFrom(
            "help-driving-breaks",
            "After four and a half hours of driving you must take a break of at least 45 minutes. You can split it into a 15 minute break followed by a 30 minute break, in that order. Waiting at a loading bay does not count as a break if you are expected to stay with the vehicle.",
          ),
        },
      ],
      trace: traceSummary(tokens(17, 1840, 104), { embed: 75, retrieve: 40, generate: 900, check: 20 }),
    },
  },
  {
    id: "standing-desk",
    result: {
      status: "unknown",
      question: { text: "Will the company pay for a standing desk?" },
      reason:
        "The closest passages cover IT hardware, workstation assessments and costs while travelling. None says whether the company pays for a desk.",
      closest: [
        quoteFrom(
          "handbook-screens",
          "If you use a screen for most of the day, you can ask for a workstation assessment.",
        ),
        quoteFrom("it-equipment", "Laptops, phones and monitors are ordered by the IT service desk."),
        quoteFrom(
          "expenses-scope",
          "Equipment for your usual place of work is not covered here and follows the purchasing process.",
        ),
      ],
      trace: traceSummary(tokens(10, 1650, 41), { embed: 90, retrieve: 50, generate: 620, check: 0 }),
    },
  },
  {
    id: "dog",
    result: {
      status: "unknown",
      question: { text: "Can I bring my dog to the depot?" },
      reason: "The documents set rules for visitors, children and passengers. None mentions dogs or other animals.",
      closest: [
        quoteFrom(
          "handbook-visitors",
          "All visitors must sign in at the gatehouse, wear a visitor badge and stay with their host.",
        ),
        quoteFrom(
          "help-driving-passengers",
          "Only company employees may travel in a company vehicle, unless your depot manager has approved a passenger in writing.",
        ),
      ],
      trace: traceSummary(tokens(9, 1520, 36), { embed: 85, retrieve: 40, generate: 580, check: 0 }),
    },
  },
];
