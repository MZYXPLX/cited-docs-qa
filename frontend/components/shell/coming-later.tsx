export function ComingLater({ title }: { title: string }) {
  return (
    <main id="content" className="mx-auto max-w-reading px-4 py-12 md:px-6 md:py-20">
      <h1 className="font-serif text-display">{title}</h1>
      <p className="mt-3 text-body text-ink-muted">Coming in a later step.</p>
    </main>
  );
}
