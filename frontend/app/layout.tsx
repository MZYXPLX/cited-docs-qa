import type { Metadata } from "next";
import { IBM_Plex_Mono, IBM_Plex_Sans, Newsreader } from "next/font/google";
import { InlineScript } from "@/components/inline-script";
import { Providers } from "@/components/providers";
import { AppHeader } from "@/components/shell/app-header";
import { PersonScope } from "@/components/shell/demo-person";
import { themeScript } from "@/lib/theme";
import "./globals.css";

const serif = Newsreader({ subsets: ["latin"], axes: ["opsz"], variable: "--font-newsreader" });
const sans = IBM_Plex_Sans({ subsets: ["latin"], variable: "--font-plex-sans" });
const mono = IBM_Plex_Mono({ subsets: ["latin"], weight: ["400", "500"], variable: "--font-plex-mono" });

export const metadata: Metadata = {
  title: { default: "Cited Docs", template: "%s | Cited Docs" },
  description: "Answers from your team’s documents, with the source passage quoted.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en-GB" className={`${serif.variable} ${sans.variable} ${mono.variable}`} suppressHydrationWarning>
      <head>
        <InlineScript html={themeScript} />
      </head>
      <body>
        <a
          href="#content"
          className="sr-only z-50 rounded-md bg-accent px-3 py-2 text-ui text-accent-ink focus:not-sr-only focus:fixed focus:top-2 focus:left-2"
        >
          Skip to content
        </a>
        <Providers>
          <AppHeader />
          {/* One target for the skip link. Pages left behind stay in the document, hidden, so their
              own elements cannot carry the id. */}
          <div id="content" tabIndex={-1} className="outline-none">
            <PersonScope>{children}</PersonScope>
          </div>
        </Providers>
      </body>
    </html>
  );
}
