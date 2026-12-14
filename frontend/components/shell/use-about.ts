import { useEffect, useState } from "react";
import { getAbout, type About } from "@/lib/api";

/** It cannot change while the page is open, so it is asked for until it arrives, then kept. */
let kept: About | null = null;

/** Whether this is the public demo (D11). Null until known, or if it could not be asked: the
 * controls stay as usual then, and the API still refuses what the demo does not allow. */
export function useAbout() {
  const [about, setAbout] = useState(kept);

  useEffect(() => {
    if (kept) return;
    let current = true;
    getAbout().then(
      (loaded) => {
        kept = loaded;
        if (current) setAbout(loaded);
      },
      () => {}, // Each screen says when the API cannot be reached.
    );
    return () => {
      current = false;
    };
  }, []);

  return about;
}
