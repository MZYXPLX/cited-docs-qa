// The one data layer. Screens import from here and nowhere deeper.
import type { ApiClient } from "./types";

export type * from "./types";

/** True when NEXT_PUBLIC_USE_MOCKS=1 (see .env.development): all data is invented. */
export const usingSampleData = process.env.NEXT_PUBLIC_USE_MOCKS === "1";

async function client(): Promise<ApiClient> {
  const { api } = usingSampleData ? await import("./mocks") : await import("./http");
  return api;
}

export async function getAskOverview() {
  return (await client()).getAskOverview();
}

export async function ask(question: string) {
  return (await client()).ask(question);
}

export async function getSourcePassage(chunkId: string) {
  return (await client()).getSourcePassage(chunkId);
}
