import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "cited-docs-qa",
  description: "Answers from your team's documents, with the source passage quoted.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en-GB">
      <body>{children}</body>
    </html>
  );
}
