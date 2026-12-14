"use client";

// From the Next.js guide "preventing flash before hydration": the script runs
// from the server HTML, and React does not warn about it on the client.
export function InlineScript({ html }: { html: string }) {
  return (
    <script
      type={typeof window === "undefined" ? "text/javascript" : "text/plain"}
      suppressHydrationWarning
      dangerouslySetInnerHTML={{ __html: html }}
    />
  );
}
