import type { Metadata } from "next";
import { IBM_Plex_Mono, IBM_Plex_Sans, Newsreader } from "next/font/google";
import { InlineScript } from "@/components/inline-script";
import { Providers } from "@/components/providers";
import { AppFooter } from "@/components/shell/app-footer";
import { AppHeader } from "@/components/shell/app-header";
import { PersonScope } from "@/components/shell/demo-person";
import { SITE_NAME } from "@/lib/site";
import { themeScript } from "@/lib/theme";
import "./globals.css";

const serif = Newsreader({ subsets: ["latin"], axes: ["opsz"], variable: "--font-newsreader" });
const sans = IBM_Plex_Sans({ subsets: ["latin"], variable: "--font-plex-sans" });
const mono = IBM_Plex_Mono({ subsets: ["latin"], weight: ["400", "500"], variable: "--font-plex-mono" });

// A page sets its own title and description; Open Graph and Twitter take theirs from those. No page
// may set `openGraph` or `twitter`, which would replace these and drop the share image.
export const metadata: Metadata = {
  // The share image's link must be absolute. Netlify gives the build the site's address as `URL`.
  metadataBase: new URL(process.env.URL || "http://localhost:3000"),
  applicationName: SITE_NAME,
  title: { default: `${SITE_NAME}: answers that quote their source`, template: `%s | ${SITE_NAME}` },
  description:
    "Ask questions about a team’s documents. Every answer quotes the passage it came from, or says it does not know.",
  openGraph: { type: "website", siteName: SITE_NAME, locale: "en_GB" },
  twitter: { card: "summary_large_image" },
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en-GB" className={`${serif.variable} ${sans.variable} ${mono.variable}`} suppressHydrationWarning>
      <head>
        <InlineScript html={themeScript} />
      </head>
      {/* A column, so that the footer sits at the bottom of a short page. */}
      <body className="flex flex-col">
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
          <div id="content" tabIndex={-1} className="flex-1 outline-none">
            <PersonScope>{children}</PersonScope>
          </div>
          <AppFooter />
        </Providers>
      </body>
    </html>
  );
}
