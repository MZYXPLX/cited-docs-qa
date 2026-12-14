"use client";

import { Lock } from "lucide-react";
import { useDemoPerson } from "@/components/shell/demo-person";
import { usingSampleData } from "@/lib/api";
import { Access } from "./access";
import { Answering } from "./answering";
import { Connections } from "./connections";

export function SettingsScreen() {
  const { people, person } = useDemoPerson();
  // Read only until the person is known, so that nothing can be changed by the wrong one.
  const readOnly = person?.isAdmin !== true;
  const admin = people?.people.find((other) => other.isAdmin);

  return (
    <main className="@container mx-auto max-w-library px-4 pt-8 pb-20 md:px-6 md:pt-14">
      <h1 className="font-serif text-display md:text-display-lg">Settings</h1>
      <p className="mt-3 text-body text-ink-muted">How answers are written, who can read what, and what is connected.</p>
      {usingSampleData && (
        <p className="mt-2 text-ui text-ink-muted">
          Sample data: these settings, people and connections are invented. Changes last until you reload.
        </p>
      )}
      {person && readOnly && (
        <p className="mt-5 flex max-w-prose gap-2.5 rounded-md border border-line bg-surface p-4 text-ui">
          <Lock aria-hidden className="mt-0.5 size-4 shrink-0 text-ink-muted" strokeWidth={1.75} />
          <span>
            You are viewing as {person.name}, so these settings are read only. Only an administrator can change
            them{admin ? `: choose ${admin.name} under Demo user to try it` : ""}.
          </span>
        </p>
      )}

      <Answering readOnly={readOnly} />
      <Access />
      <Connections />
    </main>
  );
}
