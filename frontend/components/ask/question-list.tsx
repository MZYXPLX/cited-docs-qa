import type { ExampleQuestion } from "@/lib/api";

interface Props {
  title: string;
  questions: ExampleQuestion[];
  /** Nothing can be asked for now. */
  disabled: boolean;
  onPick: (question: string) => void;
}

export function QuestionList({ title, questions, disabled, onPick }: Props) {
  if (questions.length === 0) return null;
  return (
    <section aria-label={title}>
      <h2 className="text-ui font-semibold">{title}</h2>
      <ul className="mt-2 border-t border-line">
        {questions.map((question) => (
          <li key={question.id} className="border-b border-line">
            <button
              type="button"
              onClick={() => onPick(question.text)}
              disabled={disabled}
              className="w-full py-3 text-left text-body text-ink-muted hover:text-accent disabled:cursor-default disabled:opacity-60 disabled:hover:text-ink-muted"
            >
              {question.text}
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}
