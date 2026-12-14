import type { Metadata } from "next";
import { ComingLater } from "@/components/shell/coming-later";

export const metadata: Metadata = { title: "Traces" };

export default function TracesPage() {
  return <ComingLater title="Traces" />;
}
