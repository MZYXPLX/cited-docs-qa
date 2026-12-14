import type { Metadata } from "next";
import { ComingLater } from "@/components/shell/coming-later";

export const metadata: Metadata = { title: "Documents" };

export default function DocumentsPage() {
  return <ComingLater title="Documents" />;
}
