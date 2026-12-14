import type { Metadata } from "next";
import { TracesScreen } from "@/components/traces/traces-screen";

export const metadata: Metadata = {
  title: "Traces",
  description: "What each question cost and how long each step of answering it took.",
};

export default function TracesPage() {
  return <TracesScreen />;
}
