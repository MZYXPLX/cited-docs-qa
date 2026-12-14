import type { Metadata } from "next";
import { ComingLater } from "@/components/shell/coming-later";

export const metadata: Metadata = { title: "Evaluation" };

export default function EvaluationPage() {
  return <ComingLater title="Evaluation" />;
}
