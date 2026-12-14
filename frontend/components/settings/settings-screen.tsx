import { usingSampleData } from "@/lib/api";
import { Access } from "./access";
import { Answering } from "./answering";
import { Connections } from "./connections";

export function SettingsScreen() {
  return (
    <main className="@container mx-auto max-w-library px-4 pt-8 pb-20 md:px-6 md:pt-14">
      <h1 className="font-serif text-display md:text-display-lg">Settings</h1>
      <p className="mt-3 text-body text-ink-muted">How answers are written, who can search what, and what is connected.</p>
      {usingSampleData && (
        <p className="mt-2 text-ui text-ink-muted">
          Sample data: these settings, people and connections are invented. Changes last until you reload.
        </p>
      )}

      <Answering />
      <Access />
      <Connections />
    </main>
  );
}
