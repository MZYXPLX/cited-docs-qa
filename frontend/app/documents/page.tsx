import type { Metadata } from "next";
import { DocumentsScreen } from "@/components/documents/documents-screen";

export const metadata: Metadata = {
  title: "Documents",
  description: "The documents answers come from: how each was read, and when its text last changed.",
};

export default function DocumentsPage() {
  return <DocumentsScreen />;
}
