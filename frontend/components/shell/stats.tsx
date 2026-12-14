/** Headline numbers as one ruled block. The gaps let the line colour through. */
export function StatGrid({ children, className = "" }: { children: React.ReactNode; className?: string }) {
  return (
    <dl className={`grid gap-px overflow-hidden rounded-md border border-line bg-line ${className}`}>{children}</dl>
  );
}

interface Props {
  label: string;
  value: string;
  /** Anything more to say, as further <dd> elements. */
  children?: React.ReactNode;
  className?: string;
}

export function Stat({ label, value, children, className = "" }: Props) {
  return (
    <div className={`flex flex-col bg-surface p-4 ${className}`}>
      <dt className="text-ui font-medium">{label}</dt>
      <dd className="mt-1 text-display font-semibold">{value}</dd>
      {children}
    </div>
  );
}
