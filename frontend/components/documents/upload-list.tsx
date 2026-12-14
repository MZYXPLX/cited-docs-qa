import { Check, RotateCcw, TriangleAlert, X } from "lucide-react";
import { fileSize } from "./format";
import type { UploadItem } from "./use-uploads";

interface Props {
  items: UploadItem[];
  onRetry: (item: UploadItem) => void;
  onDismiss: (id: number) => void;
  onClear: () => void;
}

export function UploadList({ items, onRetry, onDismiss, onClear }: Props) {
  if (items.length === 0) return null;
  const busy = items.some((item) => item.state === "uploading");

  return (
    <section aria-label="Uploads" className="mt-6">
      <div className="flex min-h-8 items-center justify-between gap-4">
        <h2 className="text-ui font-semibold">Uploads</h2>
        {!busy && (
          <button type="button" onClick={onClear} className="rounded-sm py-1 text-ui text-accent hover:underline">
            Clear list
          </button>
        )}
      </div>
      <ul className="mt-1 border-t border-line">
        {items.map((item) => (
          <li key={item.id} className="border-b border-line py-3">
            <div className="grid grid-cols-[minmax(0,1fr)_4rem_4.5rem] items-center gap-x-3">
              <p className="font-mono text-meta break-all">{item.file.name}</p>
              <p className="text-right font-mono text-meta text-ink-muted">{fileSize(item.file.size)}</p>
              <State item={item} />
            </div>

            {item.state === "uploading" && (
              <div
                role="progressbar"
                aria-label={`Uploading ${item.file.name}`}
                aria-valuemin={0}
                aria-valuemax={100}
                aria-valuenow={Math.round(item.progress * 100)}
                className="mt-2 h-1 overflow-hidden rounded-sm bg-line"
              >
                <div className="h-full bg-accent" style={{ width: `${item.progress * 100}%` }} />
              </div>
            )}

            {item.state === "failed" && (
              <div className="mt-1 flex flex-wrap items-center gap-x-4 gap-y-2">
                <p className="min-w-0 flex-1 basis-60 text-ui text-danger">{item.reason}</p>
                <div className="flex gap-2">
                  {item.retryable && (
                    <button
                      type="button"
                      onClick={() => onRetry(item)}
                      aria-label={`Retry ${item.file.name}`}
                      className="inline-flex h-9 items-center gap-2 rounded-md border border-line-strong px-3 text-ui font-medium hover:bg-accent-wash"
                    >
                      <RotateCcw aria-hidden className="size-4" strokeWidth={1.75} />
                      Retry
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={() => onDismiss(item.id)}
                    aria-label={`Dismiss ${item.file.name}`}
                    className="grid size-9 place-items-center rounded-md text-ink-muted hover:bg-accent-wash hover:text-ink"
                  >
                    <X aria-hidden className="size-4" strokeWidth={1.75} />
                  </button>
                </div>
              </div>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}

function State({ item }: { item: UploadItem }) {
  if (item.state === "uploading") {
    return <p className="text-right font-mono text-meta">{Math.round(item.progress * 100)}%</p>;
  }
  const done = item.state === "done";
  const Icon = done ? Check : TriangleAlert;
  return (
    <p className={`flex items-center justify-end gap-1.5 text-ui ${done ? "text-ink" : "text-danger"}`}>
      <Icon aria-hidden className={`size-4 ${done ? "text-accent" : ""}`} strokeWidth={1.75} />
      {done ? "Done" : "Failed"}
    </p>
  );
}
