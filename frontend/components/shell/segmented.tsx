interface Props<T extends string> {
  /** What is being chosen, read out but not shown. */
  label: string;
  name: string;
  options: readonly { value: T; label: string }[];
  value: T;
  onChange: (value: T) => void;
}

/** A few choices side by side: radio buttons underneath, so arrow keys move between them. */
export function Segmented<T extends string>({ label, name, options, value, onChange }: Props<T>) {
  return (
    <fieldset className="inline-flex h-10 gap-0.5 rounded-md border border-line-strong bg-surface p-0.5">
      <legend className="sr-only">{label}</legend>
      {options.map((option) => (
        <label
          key={option.value}
          className="flex cursor-pointer items-center rounded-sm px-3 text-ui font-medium text-ink-muted select-none hover:text-ink has-checked:bg-accent has-checked:text-accent-ink has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-accent"
        >
          <input
            type="radio"
            name={name}
            className="sr-only"
            checked={value === option.value}
            onChange={() => onChange(option.value)}
          />
          {option.label}
        </label>
      ))}
    </fieldset>
  );
}
