import type { Metadata } from "next";
import { SettingsScreen } from "@/components/settings/settings-screen";

export const metadata: Metadata = {
  title: "Settings",
  description: "How answers are produced, which groups can read each document, and what is connected.",
};

export default function SettingsPage() {
  return <SettingsScreen />;
}
