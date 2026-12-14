"use client";

import { Tooltip } from "radix-ui";

export function Providers({ children }: { children: React.ReactNode }) {
  return (
    <Tooltip.Provider delayDuration={250} skipDelayDuration={400}>
      {children}
    </Tooltip.Provider>
  );
}
