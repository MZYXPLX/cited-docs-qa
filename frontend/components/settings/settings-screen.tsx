"use client";

import { Lock } from "lucide-react";
import { useDemoPerson } from "@/components/shell/demo-person";
import { DemoNotice, Notice } from "@/components/shell/notice";
import { useAbout } from "@/components/shell/use-about";
import { usingSampleData } from "@/lib/api";
import { Access } from "./access";
import { Answering } from "./answering";
import { Connections } from "./connections";

export function SettingsScreen() {
  const { people, person } = useDemoPerson();
  const about = useAbout();
  // In the public demo nothing can be changed, by anyone.
  const demo = about?.writesEnabled === false;
  // Read only until the person is known, so that nothing can be changed by the wrong one.
  const readOnly = demo || person?.isAdmin !== true;
  const admin = people?.people.find((other) => other.isAdmin);

  return (
    <main className="@container mx-auto max-w-library px-4 pt-8 pb-20 md:px-6 md:pt-14">
      <h1 className="font-serif text-display md:text-display-lg">Settings</h1>
      <p className="mt-3 text-body text-ink-muted">How answers are written, who can read what, and what is connected.</p>
      {usingSampleData && (
        <p className="mt-2 text-ui text-ink-muted">
          Sample data: these settings, people and connections are invented.
          {!demo && " Changes last until you reload."}
        </p>
      )}
      {demo ? (
        <DemoNotice
          className="mt-5"
          repositoryUrl={about.repositoryUrl}
          cannot="settings and groups cannot be changed, by the administrator either"
        />
      ) : (
        person &&
        readOnly && (
          <Notice Icon={Lock} className="mt-5">
            You are viewing as {person.name}, so these settings are read only. Only an administrator can change
            them{admin ? `: choose ${admin.name} under Demo user to try it` : ""}.
          </Notice>
        )
      )}

      <Answering readOnly={readOnly} />
      <Access locked={demo} />
      <Connections demo={demo} />
    </main>
  );
}
