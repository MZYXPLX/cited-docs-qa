"use client";

import { useSearchParams } from "next/navigation";
import { useEffect, useEffectEvent } from "react";

/** The Slack bot links to `/?passage=<chunk id>`. */
const PARAMETER = "passage";

/**
 * Reports the passage named in the address. Renders nothing. It needs a Suspense boundary, so that
 * reading the address does not stop the rest of the page being rendered ahead of time.
 */
export function LinkedPassage({ onLink }: { onLink: (chunkId: string) => void }) {
  const chunkId = useSearchParams().get(PARAMETER);
  const report = useEffectEvent(onLink);

  useEffect(() => {
    if (chunkId) report(chunkId);
  }, [chunkId]);

  return null;
}

/** Takes the passage out of the address, so that a reload does not bring the panel back. */
export function forgetLinkedPassage() {
  const url = new URL(window.location.href);
  if (!url.searchParams.has(PARAMETER)) return;
  url.searchParams.delete(PARAMETER);
  window.history.replaceState(null, "", url.pathname + url.search + url.hash);
}
