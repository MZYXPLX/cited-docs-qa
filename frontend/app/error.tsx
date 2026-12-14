"use client"; // Error boundaries must be Client Components

import Link from "next/link";
import { PageMessage } from "@/components/shell/page-message";

/** Shown when a page breaks while being drawn. The error itself is left to the console. */
export default function ErrorPage({ retry }: { retry: () => void }) {
  return (
    <PageMessage
      title="Something went wrong"
      actions={
        <>
          <button
            type="button"
            onClick={() => retry()}
            className="h-10 rounded-md bg-accent px-4 text-ui font-medium text-accent-ink hover:opacity-90"
          >
            Try again
          </button>
          <Link href="/" className="rounded-sm text-ui text-accent underline underline-offset-2">
            Go to Ask
          </Link>
        </>
      }
    >
      This page could not be shown. Try again, or go back to Ask.
    </PageMessage>
  );
}
