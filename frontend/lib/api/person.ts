// Whose access the page asks with: a demo person, not a signed-in user (D12). The choice is kept
// in this browser and sent with every request; without one, the API uses its default person.
const KEY = "cited-docs.demo-person";
const HEADER = "X-Demo-Person";

/** Counts changes of person, so that what was loaded for the last one can be thrown away. */
let version = 0;
const listeners = new Set<() => void>();

export function chosenPersonId(): string | null {
  if (typeof window === "undefined") return null;
  try {
    return window.localStorage.getItem(KEY);
  } catch {
    return null; // storage blocked: the default person it is
  }
}

/** `null` goes back to the API's default person. */
export function choosePerson(personId: string | null) {
  try {
    if (personId) window.localStorage.setItem(KEY, personId);
    else window.localStorage.removeItem(KEY);
  } catch {
    // Storage blocked: the choice cannot be kept, so nothing changes.
    return;
  }
  version += 1;
  listeners.forEach((listener) => listener());
}

export function personVersion() {
  return version;
}

export function subscribeToPerson(listener: () => void) {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

/** The header that names the chosen person, if there is one. */
export function personHeader(): Record<string, string> {
  const personId = chosenPersonId();
  return personId ? { [HEADER]: personId } : {};
}
