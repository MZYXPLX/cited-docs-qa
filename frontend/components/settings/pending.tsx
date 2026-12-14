interface Props {
  /** What is being fetched, for example "the access rules". */
  what: string;
  error: string | null;
  onRetry: () => void;
}

/** Stands in for a part of the page until its data has arrived. */
export function Pending({ what, error, onRetry }: Props) {
  if (!error) {
    return (
      <p role="status" className="mt-3 text-ui text-ink-muted">
        Loading {what}
      </p>
    );
  }
  return (
    <div className="mt-3">
      <p className="text-body">
        Could not load {what}. {error}
      </p>
      <button
        type="button"
        onClick={onRetry}
        className="mt-3 h-9 rounded-md border border-line-strong px-3 text-ui font-medium hover:bg-accent-wash"
      >
        Try again
      </button>
    </div>
  );
}
