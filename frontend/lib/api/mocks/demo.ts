// The public demo (D11) on sample data: NEXT_PUBLIC_MOCK_DEMO=1 turns it on. The number of
// questions is far smaller than the API's, so that the limit can be reached by hand.
import { REPOSITORY_URL } from "../../site";
import { TooManyRequestsError } from "../errors";
import type { About } from "../types";

const DEMO = process.env.NEXT_PUBLIC_MOCK_DEMO === "1";
const MOST_CHARS = 400;
const QUESTIONS = 3;
const WINDOW_MS = 60_000;

/** When each question still counted was asked. */
let taken: number[] = [];

export function about(): About {
  return { demoMode: DEMO, writesEnabled: !DEMO, repositoryUrl: REPOSITORY_URL };
}

/** Counts a question, or refuses it in the API's words. */
export function takeQuestion(question: string) {
  if (!DEMO) return;
  if (question.length > MOST_CHARS) {
    throw new TooManyRequestsError(
      `The demo takes questions of up to ${MOST_CHARS} characters. Shorten yours and ask again.`,
      null,
    );
  }
  const now = Date.now();
  taken = taken.filter((at) => at > now - WINDOW_MS);
  if (taken.length >= QUESTIONS) {
    throw new TooManyRequestsError(
      "The demo takes only so many questions at a time. Try again in about 1 minute.",
      Math.ceil((taken[0] + WINDOW_MS - now) / 1000),
    );
  }
  taken.push(now);
}
