import type { ExampleQuestion } from "@/lib/api";

interface Props {
  title: string;
  questions: ExampleQuestion[];
  onPick: (question: string) => void;
}

export function QuestionList({ title, questions, onPick }: Props) {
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
              className="w-full py-3 text-left text-body text-ink-muted hover:text-accent"
            >
              {question.text}
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}
