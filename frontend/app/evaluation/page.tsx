import type { Metadata } from "next";
import { EvaluationScreen } from "@/components/evaluation/evaluation-screen";

export const metadata: Metadata = { title: "Evaluation" };

export default function EvaluationPage() {
  return <EvaluationScreen />;
}
