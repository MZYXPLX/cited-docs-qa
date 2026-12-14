// The layout for pages that are only words: privacy and terms.

const LINK = "rounded-sm text-accent underline underline-offset-2";

interface PageProps {
  title: string;
  /** One or two sentences under the title. */
  summary: string;
  /** The day the words last changed, as it is read, for example "14 December 2026". */
  updated: string;
  children: React.ReactNode;
}

export function ProsePage({ title, summary, updated, children }: PageProps) {
  return (
    <main className="mx-auto max-w-reading px-4 pt-8 pb-20 md:px-6 md:pt-14">
      <h1 className="font-serif text-display md:text-display-lg">{title}</h1>
      <p className="mt-3 text-body text-ink-muted">{summary}</p>
      <p className="mt-2 font-mono text-meta text-ink-muted">Last changed {updated}</p>
      <div className="mt-10 space-y-10">{children}</div>
    </main>
  );
}

export function ProseSection({ heading, children }: { heading: string; children: React.ReactNode }) {
  return (
    <section>
      <h2 className="text-question font-semibold">{heading}</h2>
      <div className="mt-3 space-y-3 text-body [&_ul]:list-disc [&_ul]:space-y-2 [&_ul]:pl-5">{children}</div>
    </section>
  );
}

/** A link to somewhere else. */
export function ProseLink({ href, children }: { href: string; children: React.ReactNode }) {
  return (
    <a href={href} className={LINK}>
      {children}
    </a>
  );
}
