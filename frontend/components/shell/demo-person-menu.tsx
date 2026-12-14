"use client";

import { Check, ChevronDown } from "lucide-react";
import { DropdownMenu } from "radix-ui";
import type { DemoPeople, Person } from "@/lib/api";
import { useDemoPerson } from "./demo-person";

/** What a person may read, in words: their groups other than Everyone, which all are in. */
function reach(person: Person, people: DemoPeople) {
  if (person.isAdmin) return "Administrator. Every group.";
  const names = people.groups
    .filter((group) => group.groupId !== "everyone" && person.groupIds.includes(group.groupId))
    .map((group) => group.name);
  return names.length > 0 ? `Everyone, ${names.join(", ")}` : "Everyone only";
}

/** Switches whom the page asks as. A demo of access by group (D12), not a sign-in. */
export function DemoPersonMenu() {
  const { people, person, choose } = useDemoPerson();
  if (!people || !person) return null;

  const [firstName] = person.name.split(" ");

  return (
    <DropdownMenu.Root modal={false}>
      <DropdownMenu.Trigger
        aria-label={`Demo user: ${person.name}. Not a sign-in.`}
        className="flex h-9 items-center gap-1.5 rounded-md px-2 text-ui hover:bg-accent-wash"
      >
        <span className="text-ink-muted">Demo user</span>
        <span className="font-medium md:hidden">{firstName}</span>
        <span className="hidden font-medium md:inline">{person.name}</span>
        <ChevronDown aria-hidden className="size-4 text-ink-muted" strokeWidth={1.75} />
      </DropdownMenu.Trigger>
      <DropdownMenu.Portal>
        <DropdownMenu.Content
          align="end"
          sideOffset={6}
          className="z-50 w-72 rounded-md border border-line bg-surface p-1 text-ui shadow-lg"
        >
          <DropdownMenu.Label className="px-2.5 pt-2 pb-2.5 text-ink-muted">
            Sample people, not accounts. Choose one to see the documents, answers and traces their groups
            allow.
          </DropdownMenu.Label>
          <DropdownMenu.Separator className="mx-1 mb-1 h-px bg-line" />
          <DropdownMenu.RadioGroup value={person.personId} onValueChange={choose}>
            {people.people.map((option) => (
              <DropdownMenu.RadioItem
                key={option.personId}
                value={option.personId}
                className="flex cursor-pointer items-start gap-2.5 rounded-sm px-2.5 py-2 outline-none select-none data-highlighted:bg-accent-wash"
              >
                <span className="flex-1">
                  <span className="block">{option.name}</span>
                  <span className="block font-mono text-meta text-ink-muted">{reach(option, people)}</span>
                </span>
                <DropdownMenu.ItemIndicator className="pt-0.5">
                  <Check aria-hidden className="size-4 text-accent" />
                </DropdownMenu.ItemIndicator>
              </DropdownMenu.RadioItem>
            ))}
          </DropdownMenu.RadioGroup>
        </DropdownMenu.Content>
      </DropdownMenu.Portal>
    </DropdownMenu.Root>
  );
}
