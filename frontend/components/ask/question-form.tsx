"use client";

interface Props {
  value: string;
  searching: boolean;
  /** The demo's limit is reached, and asking waits until it has passed. */
  waiting: boolean;
  onChange: (value: string) => void;
  onSubmit: (value: string) => void;
}

export function QuestionForm({ value, searching, waiting, onChange, onSubmit }: Props) {
  const blocked = searching || waiting || value.trim() === "";

  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        if (!blocked) onSubmit(value);
      }}
      className="flex items-end gap-2 rounded-md border border-line-strong bg-surface p-1.5 focus-within:border-accent focus-within:outline-2 focus-within:outline-accent"
    >
      <label htmlFor="question" className="sr-only">
        Your question
      </label>
      <textarea
        id="question"
        rows={1}
        value={value}
        placeholder="Type a question"
        enterKeyHint="search"
        onChange={(event) => onChange(event.target.value)}
        onKeyDown={(event) => {
          // Enter asks, Shift+Enter starts a new line.
          if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
            event.preventDefault();
            event.currentTarget.form?.requestSubmit();
          }
        }}
        className="max-h-40 min-h-10 flex-1 resize-none field-sizing-content bg-transparent px-2.5 py-2 text-body outline-none placeholder:text-ink-muted"
      />
      <button
        type="submit"
        aria-disabled={blocked}
        className="h-10 rounded-md bg-accent px-4 text-ui font-medium text-accent-ink hover:opacity-90 aria-disabled:cursor-default aria-disabled:border aria-disabled:border-line-strong aria-disabled:bg-transparent aria-disabled:text-ink-muted"
      >
        Ask
      </button>
    </form>
  );
}
