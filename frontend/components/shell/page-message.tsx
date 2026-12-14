interface Props {
  title: string;
  children: React.ReactNode;
  /** What the person can do next. */
  actions: React.ReactNode;
}

/** For a page that has nothing else to show: what happened, and the way on. */
export function PageMessage({ title, children, actions }: Props) {
  return (
    <main className="mx-auto max-w-reading px-4 pt-8 pb-20 md:px-6 md:pt-14">
      <h1 className="font-serif text-display md:text-display-lg">{title}</h1>
      <p className="mt-3 text-body text-ink-muted">{children}</p>
      <div className="mt-6 flex flex-wrap items-center gap-x-4 gap-y-2">{actions}</div>
    </main>
  );
}
