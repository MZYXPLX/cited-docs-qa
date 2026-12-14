import type { Metadata } from "next";
import Link from "next/link";
import { PageMessage } from "@/components/shell/page-message";

export const metadata: Metadata = { title: "Page not found" };

export default function NotFound() {
  return (
    <PageMessage
      title="Page not found"
      actions={
        <Link
          href="/"
          className="inline-flex h-10 items-center rounded-md bg-accent px-4 text-ui font-medium text-accent-ink hover:opacity-90"
        >
          Go to Ask
        </Link>
      }
    >
      There is nothing at this address. It may have been typed wrongly, or the page may have moved.
    </PageMessage>
  );
}
