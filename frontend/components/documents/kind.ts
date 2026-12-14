import { FileCode, FileText, FileType, Globe, type LucideIcon } from "lucide-react";
import type { DocumentKind } from "@/lib/api";

export const KINDS: Record<DocumentKind, { label: string; Icon: LucideIcon }> = {
  pdf: { label: "PDF", Icon: FileText },
  "help-page": { label: "Help page", Icon: Globe },
  markdown: { label: "Markdown", Icon: FileType },
  html: { label: "HTML", Icon: FileCode },
};
