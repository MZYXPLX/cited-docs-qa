"use client";

import { createContext, Fragment, useContext, useEffect, useMemo, useState, useSyncExternalStore } from "react";
import {
  choosePerson,
  chosenPersonId,
  listPeople,
  personVersion,
  subscribeToPerson,
  type DemoPeople,
  type Person,
} from "@/lib/api";

interface DemoPerson {
  /** Null until the people have loaded, or if they could not be. */
  people: DemoPeople | null;
  /** Whom the page asks as: the chosen person, or the API's default one. */
  person: Person | null;
  choose: (personId: string) => void;
}

const Context = createContext<DemoPerson>({ people: null, person: null, choose: () => {} });

export function useDemoPerson() {
  return useContext(Context);
}

function useVersion() {
  return useSyncExternalStore(subscribeToPerson, personVersion, () => 0);
}

/** Knows the demo people and which one the page asks as (D12). Not sign-in. */
export function DemoPersonProvider({ children }: { children: React.ReactNode }) {
  const [people, setPeople] = useState<DemoPeople | null>(null);
  const version = useVersion();

  useEffect(() => {
    let current = true;
    listPeople().then(
      (loaded) => {
        if (!current) return;
        // A person kept from an earlier visit may no longer exist: go back to the default.
        const kept = chosenPersonId();
        if (kept && !loaded.people.some((person) => person.personId === kept)) choosePerson(null);
        setPeople(loaded);
      },
      () => {}, // Each screen says when the API cannot be reached.
    );
    return () => {
      current = false;
    };
  }, []);

  const value = useMemo<DemoPerson>(() => {
    const wanted = chosenPersonId() ?? people?.defaultPersonId;
    return {
      people,
      person: people?.people.find((person) => person.personId === wanted) ?? null,
      choose: (personId) => choosePerson(personId === people?.defaultPersonId ? null : personId),
    };
    // `version` changes when the chosen person does, which the stored id alone cannot show.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [people, version]);

  return <Context value={value}>{children}</Context>;
}

/** Starts its content afresh when the person changes, so nothing loaded for the last person stays. */
export function PersonScope({ children }: { children: React.ReactNode }) {
  const version = useVersion();
  return <Fragment key={version}>{children}</Fragment>;
}
