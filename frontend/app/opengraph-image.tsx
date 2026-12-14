// The image shown when a link to the site is shared, drawn once at build time in the app's own
// type and light-theme colours: a question, the sentence that answers it, and where it came from.
import { cacheLife } from "next/cache";
import { ImageResponse } from "next/og";

export const alt =
  "Cited Docs. A question about paid holiday, answered by a highlighted sentence quoted from GOV.UK guidance.";
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

// The colours of globals.css, which an image cannot read.
const CANVAS = "#f6f7f8";
const INK = "#1a1f24";
const MUTED = "#505a65";
const LINE = "#dbe0e5";
const ACCENT = "#1c4a87";
const ACCENT_WASH = "#e5ecf7";
const HIGHLIGHT = "#ffe58a";

const NAME = "Cited Docs";
const QUESTION = "How much paid holiday do I get?";
// Word for word from GOV.UK's "Holiday entitlement", broken into lines by hand.
const QUOTE = ["Most workers who work a 5-day week must receive", "at least 28 days’ paid annual leave a year."];
const SOURCE = "GOV.UK, Holiday entitlement (OGL v3.0)";
const PROMISE = "Answers that quote the passage they came from, or say they do not know.";

/** One weight of a Google font as TrueType, cut down to the letters used. */
async function font(family: string, text: string) {
  "use cache";
  // The words are fixed, so there is nothing to fetch again until the next build.
  cacheLife("max");
  const sheet = `https://fonts.googleapis.com/css2?family=${family}&text=${encodeURIComponent(text)}`;
  const css = await (await fetch(sheet)).text();
  const file = css.match(/src: url\((.+?)\) format\('(?:opentype|truetype)'\)/)?.[1];
  if (!file) throw new Error(`Google Fonts sent no TrueType file for ${family}.`);
  return (await fetch(file)).arrayBuffer();
}

export default async function Image() {
  const [serif, sans, sansBold, mono] = await Promise.all([
    font("Newsreader:opsz,wght@36,400", QUOTE.join(" ")),
    font("IBM+Plex+Sans:wght@400", QUESTION + PROMISE),
    font("IBM+Plex+Sans:wght@600", NAME),
    font("IBM+Plex+Mono:wght@400", `${SOURCE}1`),
  ]);

  return new ImageResponse(
    (
      <div
        style={{
          width: "100%",
          height: "100%",
          display: "flex",
          flexDirection: "column",
          justifyContent: "space-between",
          padding: "60px 72px",
          background: CANVAS,
          color: INK,
          fontFamily: "Plex Sans",
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 16, fontSize: 34, fontWeight: 600 }}>
          <svg width="44" height="44" viewBox="0 0 20 20">
            <rect x="2.75" y="1.75" width="14.5" height="16.5" rx="2" fill="none" stroke={INK} strokeWidth="1.5" />
            <rect x="5.5" y="8" width="9" height="4" fill={HIGHLIGHT} />
            <path d="M6 5.5h8M6 10h8M6 14.5h5" stroke={INK} strokeWidth="1.25" />
          </svg>
          {NAME}
        </div>

        <div style={{ display: "flex", flexDirection: "column" }}>
          <div style={{ display: "flex", fontSize: 30, color: MUTED }}>{QUESTION}</div>
          <div style={{ display: "flex", flexDirection: "column", marginTop: 20, fontFamily: "Newsreader" }}>
            {QUOTE.map((line) => (
              <div
                key={line}
                style={{
                  display: "flex",
                  alignSelf: "flex-start",
                  marginLeft: -8,
                  marginTop: 6,
                  padding: "2px 8px 6px",
                  background: HIGHLIGHT,
                  fontSize: 48,
                  lineHeight: 1.2,
                }}
              >
                {line}
              </div>
            ))}
          </div>
          <div style={{ display: "flex", alignItems: "center", gap: 16, marginTop: 28, fontFamily: "Plex Mono" }}>
            <div
              style={{
                display: "flex",
                padding: "2px 12px",
                borderRadius: 6,
                background: ACCENT_WASH,
                color: ACCENT,
                fontSize: 24,
              }}
            >
              1
            </div>
            <div style={{ display: "flex", color: MUTED, fontSize: 24 }}>{SOURCE}</div>
          </div>
        </div>

        <div style={{ display: "flex", borderTop: `2px solid ${LINE}`, paddingTop: 26, fontSize: 28 }}>{PROMISE}</div>
      </div>
    ),
    {
      ...size,
      fonts: [
        { name: "Newsreader", data: serif, weight: 400, style: "normal" },
        { name: "Plex Sans", data: sans, weight: 400, style: "normal" },
        { name: "Plex Sans", data: sansBold, weight: 600, style: "normal" },
        { name: "Plex Mono", data: mono, weight: 400, style: "normal" },
      ],
    },
  );
}
