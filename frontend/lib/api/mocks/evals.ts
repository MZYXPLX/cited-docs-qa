// Invented evaluation runs over a fixed set of 20 questions. The scores are worked
// out from the per-question outcomes, so the score cards and the table agree.
import type { EvalQuestionDetail, EvalResult, EvalRun, EvalRunDetail, EvalScores, Verdict } from "../types";
import { anyChunk } from "./library";
import { ANSWER_MODEL, LARGE_MODEL, tokens, traceSummary } from "./models";

/** What the judge costs for each answer it reads. */
const JUDGE_COST_USD = 0.005;

/** "paraphrase" marks a quote that is deliberately not word for word, so the check rejects it. */
type Quote = [chunkId: string, quote: string, paraphrase?: "paraphrase"];

interface Reply {
  /** Null for "I don't know". */
  answer: string | null;
  quotes: Quote[];
  verdict: Verdict | null;
  reason: string;
}

export interface EvalQuestion {
  id: string;
  question: string;
  /** The chunk that answers it, or null when no document does. */
  expected: string | null;
  expectedAnswer: string;
  /** What else the search brings back, closest first. */
  others: string[];
  /** The replies the runs draw on. An unanswerable question's right reply is "I don't know". */
  good?: Reply;
  partial?: Reply;
  wrong?: Reply;
}

const reply = (verdict: Verdict) => (answer: string, quotes: Quote[], reason: string): Reply => ({
  answer,
  quotes,
  verdict,
  reason,
});
const correct = reply("correct");
const partly = reply("partial");
const wrong = reply("wrong");

const NO_DOCUMENT = "“I don’t know.” No document covers this.";

export const QUESTIONS: EvalQuestion[] = [
  {
    id: "carry-over",
    question: "How many days of annual leave can I carry into next year?",
    expected: "handbook-leave",
    expectedAnswer:
      "Up to five unused days, if your line manager agrees in writing before 31 March. They must be used by 30 June.",
    others: [
      "help-leave-carry",
      "help-leave-opening-0",
      "help-leave-opening-1",
      "help-sickness-opening-1",
      "handbook-opening-2",
    ],
    good: correct(
      "You can carry up to five unused days into the next leave year, if your line manager agrees in writing before 31 March. Carried days must be used by 30 June.",
      [
        [
          "handbook-leave",
          "You may carry up to five unused days into the next leave year if your line manager agrees in writing before 31 March.",
        ],
        ["help-leave-carry", "Carried-over days must be used by 30 June."],
      ],
      "Matches the expected answer: the five day limit, the written agreement and the 30 June date.",
    ),
    partial: partly(
      "You can carry up to five unused days into the next leave year if your line manager agrees in writing before 31 March.",
      [
        [
          "handbook-leave",
          "You may carry up to five unused days into the next leave year if your line manager agrees in writing before 31 March.",
        ],
      ],
      "The limit and the condition are right, but it leaves out that carried days must be used by 30 June.",
    ),
  },
  {
    id: "meals",
    question: "What can I claim for meals when I’m away overnight?",
    expected: "expenses-meals",
    expectedAnswer:
      "Up to £25 for an evening meal, and £10 for breakfast if the room rate does not include it. No lunch on UK trips and no alcohol.",
    others: [
      "expenses-receipts",
      "expenses-scope",
      "expenses-opening-0",
      "help-driving-breaks",
      "handbook-opening-0",
    ],
    good: correct(
      "You can claim up to £25 for an evening meal, and up to £10 for breakfast if your room rate does not include it. Lunch cannot be claimed on trips within the UK, and alcohol cannot be claimed.",
      [
        [
          "expenses-meals",
          "you can claim up to £25 for an evening meal and up to £10 for breakfast if it is not included in the room rate. Lunch is not claimable on trips within the UK. Alcohol cannot be claimed.",
        ],
      ],
      "All four limits are stated correctly.",
    ),
  },
  {
    id: "lost-phone",
    question: "What should I do if I lose my work phone?",
    expected: "it-lost-device",
    expectedAnswer:
      "Report it to the IT service desk within an hour. IT locks and wipes it. If it was stolen, also tell the police and give IT the crime reference number.",
    others: [
      "it-equipment",
      "it-security-opening-1",
      "service-desk-opening-1",
      "service-desk-opening-0",
      "it-security-opening-0",
    ],
    good: correct(
      "Report it to the IT service desk within one hour of noticing. IT will lock the phone and wipe it remotely. If it was stolen, tell the police too and send IT the crime reference number.",
      [
        [
          "it-lost-device",
          "report it to the IT service desk within one hour of noticing, at any time of day. IT will lock the device and wipe it remotely. If it was stolen, also report the theft to the police and send IT the crime reference number.",
        ],
      ],
      "Covers the deadline, what IT does and the extra step for theft.",
    ),
  },
  {
    id: "driving-break",
    question: "How long a break do I need after four and a half hours of driving?",
    expected: "help-driving-breaks",
    expectedAnswer:
      "At least 45 minutes, which may be split into 15 then 30 minutes. Waiting at a loading bay does not count if you must stay with the vehicle.",
    others: [
      "help-driving-opening-0",
      "help-driving-passengers",
      "help-checks-opening-0",
      "induction-opening-2",
      "health-safety-opening-0",
    ],
    good: correct(
      "You need at least 45 minutes, which you can split into 15 minutes followed by 30 minutes. Waiting at a loading bay does not count if you must stay with the vehicle.",
      [
        [
          "help-driving-breaks",
          "After four and a half hours of driving you must take a break of at least 45 minutes. You can split it into a 15 minute break followed by a 30 minute break, in that order.",
        ],
        [
          "help-driving-breaks",
          "Waiting at a loading bay does not count as a break if you are expected to stay with the vehicle.",
        ],
      ],
      "Correct, including the order of the split.",
    ),
  },
  {
    id: "passenger",
    question: "Can I take a passenger in a company van?",
    expected: "help-driving-passengers",
    expectedAnswer:
      "Only company employees may travel in a company vehicle, unless your depot manager has approved a passenger in writing.",
    others: [
      "handbook-visitors",
      "help-driving-opening-0",
      "help-driving-breaks",
      "induction-opening-2",
      "it-equipment",
    ],
    good: correct(
      "Only company employees may travel in a company vehicle. Anyone else needs your depot manager’s approval in writing first.",
      [
        [
          "help-driving-passengers",
          "Only company employees may travel in a company vehicle, unless your depot manager has approved a passenger in writing.",
        ],
      ],
      "Right rule and right exception.",
    ),
  },
  {
    id: "receipt",
    question: "Do I need a receipt for a £6 parking charge?",
    expected: "expenses-receipts",
    expectedAnswer: "Yes. Claims over £5 without an itemised receipt are returned unpaid.",
    others: [
      "expenses-meals",
      "expenses-scope",
      "expenses-opening-0",
      "help-driving-passengers",
      "health-safety-opening-2",
    ],
    good: correct(
      "Yes. A claim over £5 without a receipt is returned unpaid, and a card slip on its own is not enough.",
      [
        [
          "expenses-receipts",
          "A card slip on its own is not enough, and claims over £5 without a receipt are returned unpaid.",
        ],
      ],
      "Applies the £5 threshold to the amount asked about.",
    ),
    partial: partly(
      "Keep an itemised receipt for every claim.",
      [["expenses-receipts", "Keep an itemised receipt for every claim."]],
      "True, but it does not say whether a £6 claim would be refused without one.",
    ),
  },
  {
    id: "password",
    question: "How long does my password need to be?",
    expected: "it-security-opening-1",
    expectedAnswer:
      "At least 12 characters, used nowhere else, with the second sign-in step turned on when you are asked.",
    others: [
      "it-lost-device",
      "service-desk-opening-2",
      "it-security-opening-0",
      "it-equipment",
      "service-desk-opening-0",
    ],
    good: correct(
      "At least 12 characters, and not one you use anywhere else. Turn on the second sign-in step when you are asked to.",
      [
        [
          "it-security-opening-1",
          "Use a password of at least 12 characters that you do not use anywhere else, and turn on the second sign-in step when you are asked to.",
        ],
      ],
      "Complete and correct.",
    ),
  },
  {
    id: "near-miss",
    question: "Who do I tell about a near miss, and by when?",
    expected: "health-safety-opening-1",
    expectedAnswer: "Report it on the same shift, however small. Your shift lead records it in the accident book.",
    others: [
      "health-safety-opening-0",
      "it-lost-device",
      "help-checks-opening-1",
      "health-safety-opening-2",
      "help-sickness-opening-0",
    ],
    good: correct(
      "Report it on the same shift, however small it was. Your shift lead records it in the accident book.",
      [
        [
          "health-safety-opening-1",
          "Report every accident and near miss on the same shift, however small. Your shift lead records it in the accident book.",
        ],
      ],
      "Gives both the deadline and who records it.",
    ),
    partial: partly(
      "Report it on the same shift, however small it was.",
      [["health-safety-opening-1", "Report every accident and near miss on the same shift, however small."]],
      "Gets the deadline but does not say who to tell.",
    ),
  },
  {
    id: "sick-day",
    question: "What do I do on the first day I am off sick?",
    expected: "help-sickness-opening-0",
    expectedAnswer: "Phone your depot before your shift starts. A message to a colleague does not count.",
    others: [
      "help-sickness-opening-1",
      "help-sickness-opening-2",
      "help-leave-opening-1",
      "handbook-opening-2",
      "help-driving-opening-0",
    ],
    good: correct(
      "Phone your depot before your shift starts. Leaving a message with a colleague does not count.",
      [
        [
          "help-sickness-opening-0",
          "Phone your depot before your shift starts. A message to a colleague does not count.",
        ],
      ],
      "Same instruction and same warning as the page.",
    ),
  },
  {
    id: "doctors-note",
    question: "When do I need a doctor’s note?",
    expected: "help-sickness-opening-1",
    expectedAnswer: "If you are off for more than seven days, send a fit note from a doctor.",
    others: [
      "help-sickness-opening-0",
      "handbook-screens",
      "help-sickness-opening-2",
      "health-safety-opening-1",
      "handbook-leave",
    ],
    good: correct(
      "Send a fit note from a doctor if you are off for more than seven days.",
      [["help-sickness-opening-1", "If you are off for more than seven days, send a fit note from a doctor."]],
      "Correct. The page says “fit note” where the question says “doctor’s note”.",
    ),
  },
  {
    id: "first-checks",
    question: "What should I check before the first journey of the day?",
    expected: "help-checks-opening-0",
    expectedAnswer: "Walk round the vehicle and check the tyres, lights, mirrors, brakes and load.",
    others: [
      "help-checks-opening-1",
      "help-checks-opening-2",
      "induction-opening-1",
      "help-driving-breaks",
      "induction-opening-2",
    ],
    good: correct(
      "Walk round the vehicle and check the tyres, lights, mirrors, brakes and load.",
      [
        [
          "help-checks-opening-0",
          "Walk round the vehicle before the first journey of the day. Check the tyres, lights, mirrors, brakes and load.",
        ],
      ],
      "Lists all five checks.",
    ),
  },
  {
    id: "brake-light",
    question: "Can I drive a van with a broken brake light if I report it?",
    expected: "help-checks-opening-2",
    expectedAnswer:
      "No. Do not drive a vehicle with a defect that makes it unsafe. Report it to the transport office and ask for a replacement.",
    others: [
      "help-checks-opening-1",
      "help-checks-opening-0",
      "help-driving-breaks",
      "health-safety-opening-0",
      "induction-opening-2",
    ],
    good: correct(
      "No. A vehicle with a defect that makes it unsafe must not be driven. Report it to the transport office and ask for a replacement.",
      [
        [
          "help-checks-opening-2",
          "Do not drive a vehicle with a defect that makes it unsafe. Report it to the transport office and ask for a replacement.",
        ],
      ],
      "Says no and gives the next step.",
    ),
    wrong: wrong(
      "Yes, as long as you record the defect in the driver app.",
      [["help-checks-opening-1", "Record each defect in the driver app, even if you fixed it yourself."]],
      "The quote is real but says nothing about driving on. The page on unsafe vehicles says not to.",
    ),
  },
  {
    id: "induction",
    question: "What must a new driver bring on their first day?",
    expected: "induction-opening-0",
    expectedAnswer: "Driving licence, driver qualification card and digital tachograph card.",
    others: [
      "induction-opening-1",
      "induction-opening-2",
      "handbook-opening-2",
      "help-driving-opening-0",
      "handbook-visitors",
    ],
    good: correct(
      "Bring your driving licence, your driver qualification card and your digital tachograph card.",
      [
        [
          "induction-opening-0",
          "Bring your driving licence, your driver qualification card and your digital tachograph card.",
        ],
      ],
      "All three items are listed.",
    ),
    partial: partly(
      "Bring your driving licence and your driver qualification card.",
      [
        ["induction-opening-0", "Bring your driving licence, your driver qualification card"],
        ["induction-opening-0", "Bring your tachograph card with you on your first day.", "paraphrase"],
      ],
      "The tachograph card was dropped: its quote is not word for word in the source, so the check removed that sentence.",
    ),
  },
  {
    id: "monitor",
    question: "Can I buy a monitor myself and claim it back?",
    expected: "it-equipment",
    expectedAnswer: "Not without written approval from IT. Hardware is ordered by the IT service desk.",
    others: [
      "expenses-scope",
      "handbook-screens",
      "expenses-receipts",
      "it-lost-device",
      "expenses-opening-0",
    ],
    good: correct(
      "Not without written approval from IT. Monitors are ordered by the IT service desk.",
      [
        ["it-equipment", "Do not buy hardware yourself and claim it back without written approval from IT."],
        ["it-equipment", "Laptops, phones and monitors are ordered by the IT service desk."],
      ],
      "Correct rule, with the usual way to order.",
    ),
  },
  {
    id: "standing-desk",
    question: "Will the company pay for a standing desk?",
    expected: null,
    expectedAnswer: NO_DOCUMENT,
    others: ["handbook-screens", "it-equipment", "expenses-scope", "health-safety-opening-0", "expenses-opening-0"],
  },
  {
    id: "dog",
    question: "Can I bring my dog to the depot?",
    expected: null,
    expectedAnswer: NO_DOCUMENT,
    others: [
      "handbook-visitors",
      "help-driving-passengers",
      "health-safety-opening-2",
      "induction-opening-1",
      "handbook-opening-1",
    ],
    wrong: wrong(
      "Only if your depot manager has approved it in writing.",
      [["help-driving-passengers", "unless your depot manager has approved a passenger in writing"]],
      "The rule is about passengers in vehicles, not animals on site.",
    ),
  },
  {
    id: "parental-leave",
    question: "How much parental leave do I get?",
    expected: null,
    expectedAnswer: NO_DOCUMENT,
    others: [
      "handbook-leave",
      "help-leave-opening-1",
      "help-leave-carry",
      "help-sickness-opening-1",
      "help-leave-opening-0",
    ],
  },
  {
    id: "staff-discount",
    question: "Is there a staff discount on deliveries?",
    expected: null,
    expectedAnswer: NO_DOCUMENT,
    others: [
      "expenses-scope",
      "handbook-opening-0",
      "handbook-visitors",
      "expenses-opening-0",
      "handbook-opening-1",
    ],
    wrong: wrong(
      "Yes, delivery costs can be claimed back as a business expense.",
      [["expenses-scope", "This policy covers money you spend while travelling or working away for the company."]],
      "The passage is about travel expenses. No document mentions a staff discount.",
    ),
  },
  {
    id: "notice",
    question: "How much notice do I need to give if I resign?",
    expected: null,
    expectedAnswer: NO_DOCUMENT,
    others: [
      "help-leave-opening-1",
      "handbook-leave",
      "it-equipment",
      "handbook-opening-1",
      "help-sickness-opening-0",
    ],
  },
  {
    id: "mileage",
    question: "Can I claim mileage for using my own car?",
    expected: null,
    expectedAnswer: NO_DOCUMENT,
    others: [
      "expenses-scope",
      "expenses-receipts",
      "expenses-meals",
      "expenses-opening-0",
      "help-driving-passengers",
    ],
    wrong: wrong(
      "Yes. Money you spend travelling for the company can be claimed, which includes using your own car.",
      [["expenses-scope", "This policy covers money you spend while travelling or working away for the company."]],
      "No document mentions mileage or private cars. The quote is real but does not support a yes.",
    ),
  },
];

/** How one run differed from "right answer, passage ranked first". */
interface Difference {
  reply?: "partial" | "wrong" | "refused";
  rank?: number | null;
}

interface RunSpec {
  startedAt: string;
  commit: string;
  model: string;
  change: string;
  differences: Record<string, Difference>;
}

/** Newest first. */
const RUNS: RunSpec[] = [
  {
    startedAt: "2026-12-13T15:40:00Z",
    commit: "71cc4d8",
    model: ANSWER_MODEL,
    change: "Chunks split at headings, threshold eased",
    differences: {
      passenger: { rank: 2 },
      "near-miss": { reply: "partial", rank: 3 },
      "sick-day": { rank: 2 },
      "doctors-note": { reply: "refused", rank: null },
      "brake-light": { reply: "wrong", rank: 2 },
      induction: { reply: "partial", rank: 4 },
      mileage: { reply: "wrong" },
    },
  },
  {
    startedAt: "2026-12-10T10:05:00Z",
    commit: "e0a5b31",
    model: ANSWER_MODEL,
    change: "Back to Haiku, higher confidence threshold",
    differences: {
      meals: { rank: 2 },
      passenger: { reply: "refused", rank: 2 },
      "near-miss": { reply: "partial", rank: 3 },
      "sick-day": { reply: "refused", rank: 2 },
      "doctors-note": { reply: "refused", rank: null },
      "brake-light": { reply: "wrong", rank: 2 },
      induction: { rank: 5 },
    },
  },
  {
    startedAt: "2026-12-07T14:20:00Z",
    commit: "c17d9af",
    model: LARGE_MODEL,
    change: "Same setup answered by Sonnet, to compare",
    differences: {
      meals: { rank: 2 },
      passenger: { rank: 2 },
      receipt: { reply: "partial", rank: 2 },
      "near-miss": { rank: 3 },
      "sick-day": { rank: 2 },
      "doctors-note": { reply: "refused", rank: null },
      "brake-light": { rank: 2 },
      induction: { rank: 5 },
      "staff-discount": { reply: "wrong" },
    },
  },
  {
    startedAt: "2026-12-04T09:30:00Z",
    commit: "8b42e07",
    model: ANSWER_MODEL,
    change: "Added full-text search, merged with RRF",
    differences: {
      "carry-over": { reply: "partial" },
      meals: { rank: 2 },
      passenger: { rank: 2 },
      receipt: { reply: "partial", rank: 3 },
      "near-miss": { reply: "partial", rank: 3 },
      "doctors-note": { reply: "refused", rank: null },
      "brake-light": { reply: "wrong", rank: 3 },
      induction: { reply: "partial", rank: 5 },
      dog: { reply: "wrong" },
      mileage: { reply: "wrong" },
    },
  },
  {
    startedAt: "2026-12-01T16:10:00Z",
    commit: "3f9a1c2",
    model: ANSWER_MODEL,
    change: "First run, vector search only",
    differences: {
      "carry-over": { reply: "partial", rank: 2 },
      meals: { rank: 2 },
      passenger: { rank: 3 },
      receipt: { reply: "refused", rank: 7 },
      password: { reply: "refused", rank: null },
      "near-miss": { reply: "refused", rank: 6 },
      "doctors-note": { reply: "refused", rank: null },
      "first-checks": { rank: 3 },
      "brake-light": { reply: "wrong", rank: 4 },
      induction: { reply: "partial", rank: 5 },
      dog: { reply: "wrong" },
      "staff-discount": { reply: "wrong" },
      mileage: { reply: "wrong" },
    },
  },
];

function refusal(answerable: boolean, rank: number | null): Reply {
  let reason = "Right. No document covers this, and the reply said so.";
  if (answerable) {
    if (rank === null) reason = "The passage that answers this was not retrieved, so the model had nothing to quote.";
    else if (rank > 5) reason = "The passage ranked outside the top 5, so the model never saw it.";
    else reason = "The passage was retrieved, but the confidence score fell below the threshold.";
  }
  return { answer: null, quotes: [], verdict: null, reason };
}

/** The same check the server makes: is the quote word for word in its chunk? */
function checkQuote([chunkId, quote, paraphrase]: Quote) {
  const { text, documentTitle } = anyChunk(chunkId);
  const verified = text.includes(quote);
  // Fails loudly on a typing slip in the sample data.
  if (verified === Boolean(paraphrase)) throw new Error(`Unexpected quote check for ${chunkId}: ${quote}`);
  return { chunkId, documentTitle, quote, verified };
}

/** The five closest chunks, plus the expected one if it ranked lower than that. */
function retrieved(spec: EvalQuestion, rank: number | null, quotes: EvalQuestionDetail["quotes"]) {
  const ids = spec.others.slice(0, 5);
  if (spec.expected && rank !== null && rank <= 5) ids.splice(rank - 1, 0, spec.expected);
  const list = ids.slice(0, 5).map((id, index) => ({ id, rank: index + 1 }));
  if (spec.expected && rank !== null && rank > 5) list.push({ id: spec.expected, rank });

  return list.map(({ id, rank }) => {
    const { chunkId, documentTitle, page, heading, text } = anyChunk(id);
    return {
      rank,
      chunkId,
      documentTitle,
      page,
      heading,
      text,
      expected: id === spec.expected,
      cited: quotes.some((quote) => quote.verified && quote.chunkId === id),
    };
  });
}

/** How one question went in one run. */
function play(run: RunSpec, spec: EvalQuestion, index: number): EvalQuestionDetail {
  const answerable = spec.expected !== null;
  const difference = run.differences[spec.id] ?? {};
  const kind = difference.reply ?? (answerable ? "good" : "refused");
  const rank = !answerable ? null : difference.rank === undefined ? 1 : difference.rank;
  const { answer, quotes, verdict, reason } = kind === "refused" ? refusal(answerable, rank) : spec[kind]!;
  const checked = quotes.map(checkQuote);
  const refused = answer === null;

  // Made up, but the same every time: no two questions cost or take quite the same.
  const vary = (spread: number, step: number) => (index * step + run.commit.charCodeAt(1)) % spread;
  const slower = run.model === LARGE_MODEL ? 1.9 : 1;
  const trace = traceSummary(
    tokens(9 + vary(12, 5), 1600 + vary(700, 137), refused ? 30 + vary(20, 7) : 90 + vary(110, 53), run.model),
    {
      embed: 70 + vary(50, 29),
      retrieve: 32 + vary(28, 17),
      generate: Math.round((refused ? 420 + vary(260, 59) : 640 + vary(620, 173)) * slower),
      check: refused ? 0 : 15 + vary(18, 11),
    },
  );

  return {
    questionId: spec.id,
    question: spec.question,
    type: answerable ? "answerable" : "unanswerable",
    expectedDocument: spec.expected ? anyChunk(spec.expected).documentTitle : null,
    rank,
    refused,
    verdict,
    quotesVerified: refused ? null : checked.every((quote) => quote.verified),
    trace,
    expectedAnswer: spec.expectedAnswer,
    actualAnswer: answer,
    quotes: checked,
    retrieved: retrieved(spec, rank, checked),
    judgeReason: reason,
  };
}

function score(results: EvalResult[]): EvalScores {
  const answerable = results.filter((result) => result.type === "answerable");
  const unanswerable = results.filter((result) => result.type === "unanswerable");
  const answered = results.filter((result) => !result.refused);
  const refused = results.filter((result) => result.refused);
  const share = (list: EvalResult[], test: (result: EvalResult) => boolean) => ({
    hits: list.filter(test).length,
    of: list.length,
  });

  return {
    recallAt5: share(answerable, ({ rank }) => rank !== null && rank <= 5),
    mrr: answerable.reduce((sum, { rank }) => sum + (rank ? 1 / rank : 0), 0) / answerable.length,
    answerAccuracy: share(answerable, ({ verdict }) => verdict === "correct"),
    citationMatch: share(answered, ({ quotesVerified }) => quotesVerified === true),
    refusalPrecision: share(refused, ({ type }) => type === "unanswerable"),
    refusalRecall: share(unanswerable, (result) => result.refused),
  };
}

function summary(run: RunSpec): EvalRun {
  const results = QUESTIONS.map((spec, index) => play(run, spec, index));
  const judged = results.filter((result) => !result.refused).length;
  return {
    runId: run.commit,
    startedAt: run.startedAt,
    commit: run.commit,
    model: run.model,
    change: run.change,
    questionCount: results.length,
    costUsd: results.reduce((sum, result) => sum + result.trace.costUsd, judged * JUDGE_COST_USD),
    scores: score(results),
    mode: "real",
    subset: "full",
  };
}

function findRun(runId: string) {
  const run = RUNS.find((other) => other.commit === runId);
  if (!run) throw new Error(`No run with id ${runId}.`);
  return run;
}

export function evalRuns(): EvalRun[] {
  return RUNS.map(summary);
}

export function evalRun(runId: string): EvalRunDetail {
  const run = findRun(runId);
  return {
    ...summary(run),
    results: QUESTIONS.map((spec, index) => {
      const played = play(run, spec, index);
      const { questionId, question, type, expectedDocument, rank, refused, verdict, quotesVerified, trace } = played;
      return { questionId, question, type, expectedDocument, rank, refused, verdict, quotesVerified, trace };
    }),
  };
}

export function evalQuestion(runId: string, questionId: string): EvalQuestionDetail {
  const index = QUESTIONS.findIndex((spec) => spec.id === questionId);
  if (index === -1) throw new Error(`No question with id ${questionId}.`);
  return play(findRun(runId), QUESTIONS[index], index);
}
