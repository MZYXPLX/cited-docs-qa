"use client";

import { Check, TriangleAlert } from "lucide-react";
import { useState } from "react";
import { message, time } from "@/components/documents/format";
import {
  getAnswerSettings,
  saveAnswerSettings,
  usingSampleData,
  type AnswerSettings,
  type AnswerSettingsOverview,
} from "@/lib/api";
import { Pending } from "./pending";
import { useLoad } from "./use-load";

const TOP_K = [3, 5, 8, 10, 15, 20];

type Save =
  | { state: "idle" }
  | { state: "saving" }
  | { state: "saved"; at: string }
  | { state: "failed"; reason: string };

const same = (a: AnswerSettings, b: AnswerSettings) =>
  a.model === b.model && a.confidenceThreshold === b.confidenceThreshold && a.topK === b.topK;

/** `readOnly` shows the settings without the means to change them: only an administrator may. */
export function Answering({ readOnly }: { readOnly: boolean }) {
  const { data, setData, error, retry } = useLoad(getAnswerSettings);

  return (
    <section aria-labelledby="answering" className="mt-10">
      <h2 id="answering" className="text-question font-semibold">
        Answering
      </h2>
      {data ? (
        <Form overview={data} readOnly={readOnly} onSaved={(settings) => setData({ ...data, settings })} />
      ) : (
        <Pending what="the answer settings" error={error} onRetry={retry} />
      )}
    </section>
  );
}

interface FormProps {
  overview: AnswerSettingsOverview;
  readOnly: boolean;
  onSaved: (saved: AnswerSettings) => void;
}

function Form({ overview, readOnly, onSaved }: FormProps) {
  const [draft, setDraft] = useState<AnswerSettings | null>(null);
  const [save, setSave] = useState<Save>({ state: "idle" });

  const settings = draft ?? overview.settings;
  const dirty = !same(settings, overview.settings);
  const saving = save.state === "saving";

  function change(update: Partial<AnswerSettings>) {
    setDraft({ ...settings, ...update });
    if (save.state !== "saving") setSave({ state: "idle" });
  }

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (!dirty || saving || readOnly) return;
    setSave({ state: "saving" });
    try {
      const saved = await saveAnswerSettings(settings);
      onSaved(saved);
      // Anything changed while saving stays as an unsaved change.
      setDraft((latest) => (latest && !same(latest, saved) ? latest : null));
      setSave({ state: "saved", at: new Date().toISOString() });
    } catch (reason) {
      setSave({ state: "failed", reason: message(reason) });
    }
  }

  return (
    <form onSubmit={submit} className="mt-3">
      {/* A disabled fieldset turns every control in it off, so read-only needs no flag on each. */}
      <fieldset disabled={readOnly} className="divide-y divide-line rounded-md border border-line bg-surface">
        <legend className="sr-only">{readOnly ? "Answer settings, read only" : "Answer settings"}</legend>
        <Setting>
          <div>
            <p id="model-label" className="text-ui font-semibold">
              Answer model
            </p>
            <p id="model-hint" className="mt-1 text-ui text-ink-muted">
              Which model writes the answer. It changes speed and cost.
            </p>
          </div>
          <div role="radiogroup" aria-labelledby="model-label" aria-describedby="model-hint" className="space-y-3">
            {overview.models.map((model) => (
              <label key={model.modelId} className="flex cursor-pointer gap-2.5">
                <input
                  type="radio"
                  name="model"
                  value={model.modelId}
                  checked={settings.model === model.modelId}
                  onChange={() => change({ model: model.modelId })}
                  aria-labelledby={`${model.modelId}-name`}
                  aria-describedby={`${model.modelId}-note`}
                  className="mt-0.5 size-4 shrink-0 accent-accent"
                />
                <span className="min-w-0">
                  <span id={`${model.modelId}-name`} className="block text-ui font-medium">
                    {model.name}
                  </span>
                  <span className="block font-mono text-meta break-all text-ink-muted">{model.modelId}</span>
                  <span id={`${model.modelId}-note`} className="block text-ui text-ink-muted">
                    {model.note}
                  </span>
                </span>
              </label>
            ))}
          </div>
        </Setting>

        <Setting>
          <div>
            <label htmlFor="threshold" className="text-ui font-semibold">
              “I don’t know” threshold
            </label>
            <p id="threshold-hint" className="mt-1 text-ui text-ink-muted">
              How well the best passage must match. Raise it and more questions get “I don’t know”.
            </p>
          </div>
          <div className="flex items-center gap-3 self-start">
            <input
              id="threshold"
              type="range"
              min={0}
              max={1}
              step={0.05}
              value={settings.confidenceThreshold}
              onChange={(event) => change({ confidenceThreshold: Number(event.target.value) })}
              aria-describedby="threshold-hint"
              aria-valuetext={settings.confidenceThreshold.toFixed(2)}
              className="h-6 min-w-0 flex-1 cursor-pointer accent-accent"
            />
            <output htmlFor="threshold" className="w-10 shrink-0 text-right font-mono text-ui">
              {settings.confidenceThreshold.toFixed(2)}
            </output>
          </div>
        </Setting>

        <Setting>
          <div>
            <label htmlFor="top-k" className="text-ui font-semibold">
              Passages retrieved (top k)
            </label>
            <p id="top-k-hint" className="mt-1 text-ui text-ink-muted">
              How many passages the model reads. More can catch a spread-out answer, and costs more.
            </p>
          </div>
          <div className="self-start">
            <select
              id="top-k"
              value={settings.topK}
              onChange={(event) => change({ topK: Number(event.target.value) })}
              aria-describedby="top-k-hint"
              className="h-9 min-w-24 rounded-md border border-line-strong bg-surface px-2 text-ui"
            >
              {TOP_K.map((k) => (
                <option key={k} value={k}>
                  {k}
                </option>
              ))}
            </select>
          </div>
        </Setting>
      </fieldset>

      {!readOnly && (
        <div className="mt-4 flex flex-wrap items-center gap-x-4 gap-y-2">
          <button
            type="submit"
            aria-disabled={!dirty || saving}
            className="h-10 rounded-md border border-accent bg-accent px-4 text-ui font-medium text-accent-ink hover:opacity-90 aria-disabled:cursor-default aria-disabled:border-line-strong aria-disabled:bg-transparent aria-disabled:text-ink-muted aria-disabled:hover:opacity-100"
          >
            {saving ? "Saving" : "Save changes"}
          </button>
          <p role="status" className="text-ui">
            <SaveNote save={save} dirty={dirty} />
          </p>
        </div>
      )}
    </form>
  );
}

function SaveNote({ save, dirty }: { save: Save; dirty: boolean }) {
  if (save.state === "saving") return <span className="sr-only">Saving the settings</span>;
  if (save.state === "failed") {
    return (
      <span className="inline-flex items-center gap-1.5 text-danger">
        <TriangleAlert aria-hidden className="size-4 shrink-0" strokeWidth={1.75} />
        Not saved. {save.reason}
      </span>
    );
  }
  if (dirty) return <span className="text-ink-muted">Unsaved changes.</span>;
  if (save.state === "idle") return null;
  return (
    <span className="inline-flex items-center gap-1.5">
      <Check aria-hidden className="size-4 shrink-0 text-accent" strokeWidth={1.75} />
      Saved at {time(save.at)}.{usingSampleData && " In this preview, answers do not change."}
    </span>
  );
}

/** Name and explanation on one side, the control on the other once there is room. */
function Setting({ children }: { children: React.ReactNode }) {
  return <div className="grid gap-3 p-4 @2xl:grid-cols-2 @2xl:gap-8">{children}</div>;
}
