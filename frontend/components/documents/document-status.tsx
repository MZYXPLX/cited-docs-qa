import { Check, LoaderCircle, TriangleAlert } from "lucide-react";
import type { DocumentStatus } from "@/lib/api";

const STATES = {
  ready: { label: "Ready", Icon: Check, text: "text-ink-muted", icon: "" },
  processing: { label: "Processing", Icon: LoaderCircle, text: "text-accent", icon: "animate-spin" },
  failed: { label: "Failed", Icon: TriangleAlert, text: "text-danger", icon: "" },
} as const;

export function StatusLabel({ status }: { status: DocumentStatus }) {
  const { label, Icon, text, icon } = STATES[status.state];
  return (
    <span className={`inline-flex items-center gap-1.5 whitespace-nowrap text-ui ${text}`}>
      <Icon aria-hidden className={`size-4 ${icon}`} strokeWidth={1.75} />
      {label}
    </span>
  );
}
