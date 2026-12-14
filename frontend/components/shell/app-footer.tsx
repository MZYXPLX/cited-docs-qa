import Link from "next/link";
import { CC_BY_SA_URL, OGL_URL, REPOSITORY_URL } from "@/lib/site";

const LINK = "rounded-sm underline underline-offset-2 hover:text-ink";

/** Left aligned, so that the side panel on a wide screen covers none of it. */
export function AppFooter() {
  return (
    <footer className="border-t border-line px-4 py-4 font-mono text-meta text-ink-muted md:px-6">
      <ul className="flex flex-wrap gap-x-5">
        <li>
          <Link href="/privacy" className={`inline-block py-1 ${LINK}`}>
            Privacy
          </Link>
        </li>
        <li>
          <Link href="/terms" className={`inline-block py-1 ${LINK}`}>
            Terms
          </Link>
        </li>
        <li>
          <a href={REPOSITORY_URL} className={`inline-block py-1 ${LINK}`}>
            Source on GitHub
          </a>
        </li>
      </ul>
      <p className="mt-1">
        Demo documents: GOV.UK and HSE (
        <a href={OGL_URL} className={LINK}>
          OGL v3.0
        </a>
        ), GitLab Docs (
        <a href={CC_BY_SA_URL} className={LINK}>
          CC BY-SA 4.0
        </a>
        ).
      </p>
    </footer>
  );
}
