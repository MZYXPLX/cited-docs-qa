import type { Metadata } from "next";
import { EvaluationScreen } from "@/components/evaluation/evaluation-screen";

export const metadata: Metadata = {
  title: "Evaluation",
  description: "Scores from a fixed set of questions: retrieval, accuracy, citations and refusals, run by run.",
};

export default function EvaluationPage() {
  return <EvaluationScreen />;
}
