import type { Metadata } from "next";
import { ComingLater } from "@/components/shell/coming-later";

export const metadata: Metadata = { title: "Settings" };

export default function SettingsPage() {
  return <ComingLater title="Settings" />;
}
