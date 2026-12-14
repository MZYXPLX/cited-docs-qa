import { Lock, type LucideIcon } from "lucide-react";
import { REPOSITORY_URL } from "@/lib/site";

interface NoticeProps {
  Icon: LucideIcon;
  className?: string;
  children: React.ReactNode;
}

/** A calm, boxed remark about what can be done here just now. */
export function Notice({ Icon, className = "", children }: NoticeProps) {
  return (
    <div className={`flex max-w-prose gap-2.5 rounded-md border border-line bg-surface p-4 text-ui ${className}`}>
      <Icon aria-hidden className="mt-0.5 size-4 shrink-0 text-ink-muted" strokeWidth={1.75} />
      <div className="min-w-0">{children}</div>
    </div>
  );
}

interface DemoNoticeProps {
  /** From `getAbout`. */
  repositoryUrl: string | null;
  /** What cannot be done here, for example "files cannot be added". */
  cannot: string;
  className?: string;
}

/** Why the controls are off in the public demo, and where they work. */
export function DemoNotice({ repositoryUrl, cannot, className }: DemoNoticeProps) {
  return (
    <Notice Icon={Lock} className={className}>
      This public demo is read-only, so {cannot}. To try that, run Cited Docs on your own computer:{" "}
      <a
        href={`${repositoryUrl ?? REPOSITORY_URL}#run-locally`}
        className="rounded-sm text-accent underline underline-offset-2"
      >
        the README says how
      </a>
      .
    </Notice>
  );
}
