"use client";

import { Search } from "lucide-react";
import { useState } from "react";
import { cost, count, seconds } from "@/components/ask/format";
import { plain } from "@/components/documents/format";
import type { EvalResult, QuestionType } from "@/lib/api";
import { AnswerLabel, failed, QuotesLabel, RankLabel, rankText, RefusalLabel } from "./outcome";

const TYPES: Record<QuestionType, string> = { answerable: "Answerable", unanswerable: "Unanswerable" };

const CONTROL = "h-9 rounded-md border border-line-strong bg-surface text-ui";

const expected = ({ expectedDocument }: EvalResult) => expectedDocument ?? "none";

interface Props {
  results: EvalResult[];
  openId: string | null;
  onOpen: (questionId: string, opener: HTMLElement) => void;
}

export function QuestionTable({ results, openId, onOpen }: Props) {
  const [query, setQuery] = useState("");
  const [type, setType] = useState<QuestionType | "all">("all");
  const [onlyFailures, setOnlyFailures] = useState(false);

  const wanted = plain(query.trim());
  const shown = results
    .filter((result) => type === "all" || result.type === type)
    .filter((result) => !onlyFailures || failed(result))
    .filter((result) => plain(`${result.question} ${result.expectedDocument ?? ""}`).includes(wanted));
  const filtered = shown.length !== results.length;

  return (
    <section aria-labelledby="questions" className="mt-10">
      <div className="flex flex-wrap items-baseline gap-x-3">
        <h2 id="questions" className="text-question font-semibold">
          Questions
        </h2>
        <p role="status" className="font-mono text-meta text-ink-muted">
          {filtered ? `${shown.length} of ${count(results.length, "question")}` : count(results.length, "question")}
        </p>
      </div>

      <div className="@container">
        <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-2">
          <div className="relative min-w-0 flex-1 basis-full @lg:basis-56">
            <Search
              aria-hidden
              className="pointer-events-none absolute top-2.5 left-2.5 size-4 text-ink-muted"
              strokeWidth={1.75}
            />
            <input
              type="search"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              aria-label="Search questions or documents"
              placeholder="Search questions or documents"
              className={`${CONTROL} w-full pr-2.5 pl-8 placeholder:text-ink-muted`}
            />
          </div>
          <select
            aria-label="Type of question"
            value={type}
            onChange={(event) => setType(event.target.value as QuestionType | "all")}
            className={`${CONTROL} flex-1 px-2 @lg:flex-none`}
          >
            <option value="all">All types</option>
            {Object.entries(TYPES).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
          <label className="flex h-9 cursor-pointer items-center gap-2 text-ui select-none">
            <input
              type="checkbox"
              checked={onlyFailures}
              onChange={(event) => setOnlyFailures(event.target.checked)}
              className="size-4 accent-accent"
            />
            Failures only ({results.filter(failed).length})
          </label>
        </div>

        {shown.length === 0 ? (
          <div className="mt-3 border-y border-line py-8 text-center">
            <p className="text-body">No questions match.</p>
            <button
              type="button"
              onClick={() => {
                setQuery("");
                setType("all");
                setOnlyFailures(false);
              }}
              className="mt-3 h-9 rounded-md border border-line-strong px-3 text-ui font-medium hover:bg-accent-wash"
            >
              Clear search and filters
            </button>
          </div>
        ) : (
          <>
            <Table results={shown} openId={openId} onOpen={onOpen} />
            <List results={shown} openId={openId} onOpen={onOpen} />
          </>
        )}
      </div>
    </section>
  );
}

/** Columns leave as the space narrows; what they said moves under the question or into the detail panel. */
function Table({ results, openId, onOpen }: Props) {
  const number = "px-2 py-3 text-right font-mono text-meta leading-5";
  return (
    <table className="mt-3 hidden w-full table-fixed border-collapse text-left @2xl:table">
      <thead className="border-b border-line-strong align-bottom text-meta text-ink-muted">
        <tr>
          <th scope="col" className="px-2 py-2 font-medium">
            Question
          </th>
          <th scope="col" className="hidden w-28 px-2 py-2 font-medium @5xl:table-cell">
            Type
          </th>
          <th scope="col" className="hidden w-40 px-2 py-2 font-medium @min-[68rem]:table-cell">
            Expected document
          </th>
          <th scope="col" className="w-24 px-2 py-2 font-medium">
            Retrieved at rank
          </th>
          <th scope="col" className="w-32 px-2 py-2 font-medium">
            Answer
          </th>
          <th scope="col" className="hidden w-28 px-2 py-2 font-medium @3xl:table-cell">
            Quotes
          </th>
          <th scope="col" className="hidden w-24 px-2 py-2 font-medium @3xl:table-cell">
            Refused correctly
          </th>
          <th scope="col" className="hidden w-24 px-2 py-2 text-right font-medium @4xl:table-cell">
            Cost
          </th>
          <th scope="col" className="hidden w-18 px-2 py-2 text-right font-medium @4xl:table-cell">
            Time
          </th>
        </tr>
      </thead>
      <tbody>
        {results.map((result) => {
          const open = openId === result.questionId;
          return (
            <tr
              key={result.questionId}
              // The question button is the keyboard route; the rest of the row is for the mouse.
              onClick={(event) => onOpen(result.questionId, event.currentTarget.querySelector("button")!)}
              className={`cursor-pointer border-b border-line align-top text-ui hover:bg-accent-wash ${open ? "bg-accent-wash" : ""}`}
            >
              <td className="px-2 py-3">
                <button
                  type="button"
                  aria-haspopup="dialog"
                  aria-expanded={open}
                  className="rounded-sm text-left font-medium hover:underline"
                >
                  {result.question}
                </button>
                <p className="flex flex-wrap gap-x-3 font-mono text-meta text-ink-muted @min-[68rem]:hidden">
                  <span className="@5xl:hidden">{TYPES[result.type]}</span>
                  {result.expectedDocument && <span>{result.expectedDocument}</span>}
                </p>
              </td>
              <td className="hidden px-2 py-3 @5xl:table-cell">{TYPES[result.type]}</td>
              <td
                className={`hidden px-2 py-3 @min-[68rem]:table-cell ${result.expectedDocument ? "" : "text-ink-muted"}`}
              >
                {expected(result)}
              </td>
              <td className="px-2 py-3">
                <RankLabel result={result} />
              </td>
              <td className="px-2 py-3">
                <AnswerLabel result={result} />
              </td>
              <td className="hidden px-2 py-3 @3xl:table-cell">
                <QuotesLabel result={result} />
              </td>
              <td className="hidden px-2 py-3 @3xl:table-cell">
                <RefusalLabel result={result} />
              </td>
              <td className={`hidden @4xl:table-cell ${number}`}>{cost(result.trace)}</td>
              <td className={`hidden @4xl:table-cell ${number}`}>{seconds(result.trace)}</td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}

function List({ results, openId, onOpen }: Props) {
  return (
    <ul className="mt-3 border-t border-line @2xl:hidden">
      {results.map((result) => (
        <li key={result.questionId} className="border-b border-line">
          <button
            type="button"
            aria-haspopup="dialog"
            aria-expanded={openId === result.questionId}
            onClick={(event) => onOpen(result.questionId, event.currentTarget)}
            className="block w-full py-3 text-left"
          >
            <span className="block text-ui font-medium">{result.question}</span>
            <span className="mt-1 flex flex-wrap items-center gap-x-4 gap-y-1 text-ui">
              <AnswerLabel result={result} />
              {result.quotesVerified === false && <QuotesLabel result={result} />}
              {result.type === "unanswerable" && !result.refused && (
                <span className="text-danger">should not have answered</span>
              )}
            </span>
            <span className="mt-1 flex flex-wrap gap-x-3 font-mono text-meta text-ink-muted">
              <span>{TYPES[result.type]}</span>
              {result.expectedDocument && <span>{result.expectedDocument}</span>}
              {result.type === "answerable" && (
                <span>{result.rank === null ? rankText(result) : `rank ${rankText(result)}`}</span>
              )}
              <span>{cost(result.trace)}</span>
              <span>{seconds(result.trace)}</span>
            </span>
          </button>
        </li>
      ))}
    </ul>
  );
}
