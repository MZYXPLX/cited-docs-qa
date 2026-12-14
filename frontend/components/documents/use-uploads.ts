import { useRef, useState } from "react";
import { uploadDocuments } from "@/lib/api";
import { message } from "./format";

export interface UploadItem {
  id: number;
  file: File;
  state: "uploading" | "done" | "failed";
  progress: number;
  reason: string | null;
  retryable: boolean;
}

const started = { state: "uploading", progress: 0, reason: null, retryable: false } as const;

/** The files sent in this visit and how each one got on. */
export function useUploads(onAdded: () => void) {
  const [items, setItems] = useState<UploadItem[]>([]);
  const [announcement, setAnnouncement] = useState("");
  const nextId = useRef(0);

  const change = (id: number, patch: Partial<UploadItem>) =>
    setItems((current) => current.map((item) => (item.id === id ? { ...item, ...patch } : item)));

  async function send(batch: UploadItem[]) {
    let added = 0;
    const settled = new Set<number>();
    setAnnouncement(batch.length === 1 ? `Uploading ${batch[0].file.name}` : `Uploading ${batch.length} files`);
    try {
      await uploadDocuments(
        batch.map((item) => item.file),
        (update) => {
          const { id } = batch[update.index];
          if (update.state === "uploading") return change(id, { progress: update.progress });
          settled.add(id);
          if (update.state === "done") {
            added += 1;
            change(id, { state: "done", progress: 1 });
            return onAdded();
          }
          change(id, { state: "failed", reason: update.reason, retryable: update.retryable });
        },
      );
    } catch (error) {
      for (const { id } of batch) {
        if (!settled.has(id)) change(id, { state: "failed", reason: message(error), retryable: true });
      }
    }
    const failed = batch.length - added;
    setAnnouncement(
      [added > 0 && `${added} added to the library`, failed > 0 && `${failed} not added`].filter(Boolean).join(", "),
    );
  }

  function add(files: File[]) {
    if (files.length === 0) return;
    const batch = files.map((file) => ({ ...started, id: (nextId.current += 1), file }));
    setItems((current) => [...batch, ...current]);
    void send(batch);
  }

  function retry(item: UploadItem) {
    const again = { ...item, ...started };
    change(item.id, again);
    void send([again]);
  }

  const dismiss = (id: number) => setItems((current) => current.filter((item) => item.id !== id));

  /** Keeps only the files still on their way. */
  const clearFinished = () => setItems((current) => current.filter((item) => item.state === "uploading"));

  return { items, announcement, add, retry, dismiss, clearFinished };
}
