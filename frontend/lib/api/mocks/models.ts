// The models the sample data pretends to use, and their list prices, so that
// every invented cost follows from an invented token count.
import type { StageDetail, TraceSummary } from "../types";

export const EMBED_MODEL = "voyage-4";
export const ANSWER_MODEL = "claude-haiku-5-5";
export const LARGE_MODEL = "claude-sonnet-5-5";

/** US dollars per million tokens. */
const PRICES: Record<string, { in: number; out: number }> = {
  [EMBED_MODEL]: { in: 0.06, out: 0 },
  [ANSWER_MODEL]: { in: 0.1, out: 0.5 },
  [LARGE_MODEL]: { in: 2, out: 10 },
};

export interface Usage {
  /** The model that wrote the answer. */
  model: string;
  embedTokens: number;
  inputTokens: number;
  outputTokens: number;
}

export function tokens(embedTokens: number, inputTokens: number, outputTokens: number, model = ANSWER_MODEL): Usage {
  return { model, embedTokens, inputTokens, outputTokens };
}

const price = (model: string, tokensIn: number, tokensOut: number) =>
  (tokensIn * PRICES[model].in + tokensOut * PRICES[model].out) / 1_000_000;

/** Search and the quote check run on our own server, so they call no model. */
export function stageDetails({ model, embedTokens, inputTokens, outputTokens }: Usage): StageDetail[] {
  const own = { model: null, tokensIn: null, tokensOut: null, costUsd: 0 };
  return [
    {
      stage: "embed",
      model: EMBED_MODEL,
      tokensIn: embedTokens,
      tokensOut: null,
      costUsd: price(EMBED_MODEL, embedTokens, 0),
    },
    { stage: "retrieve", ...own },
    {
      stage: "generate",
      model,
      tokensIn: inputTokens,
      tokensOut: outputTokens,
      costUsd: price(model, inputTokens, outputTokens),
    },
    { stage: "check", ...own },
  ];
}

export function traceSummary(usage: Usage, latencyMs: TraceSummary["latencyMs"]): TraceSummary {
  return { costUsd: stageDetails(usage).reduce((sum, stage) => sum + stage.costUsd, 0), latencyMs };
}
