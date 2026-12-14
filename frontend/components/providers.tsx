"use client";

import { Tooltip } from "radix-ui";
import { DemoPersonProvider } from "./shell/demo-person";

export function Providers({ children }: { children: React.ReactNode }) {
  return (
    <DemoPersonProvider>
      <Tooltip.Provider delayDuration={250} skipDelayDuration={400}>
        {children}
      </Tooltip.Provider>
    </DemoPersonProvider>
  );
}
