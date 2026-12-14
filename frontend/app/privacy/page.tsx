import type { Metadata } from "next";
import { ProseLink, ProsePage, ProseSection } from "@/components/shell/prose";
import { ISSUES_URL } from "@/lib/site";

export const metadata: Metadata = {
  title: "Privacy",
  description: "What the Cited Docs demo stores, for how long, and who else processes your questions.",
};

export default function PrivacyPage() {
  return (
    <ProsePage
      title="Privacy"
      summary="Cited Docs is a portfolio project with a public demo. It has no accounts and asks for no personal details. Please do not type any into a question."
      updated="14 December 2026"
    >
      <ProseSection heading="No accounts">
        <p>
          There is nothing to sign up for or sign in to. The “demo user” in the header is a made-up person at an invented
          company. Choosing one shows how access to documents works. It is not a sign-in and says nothing about you.
        </p>
      </ProseSection>

      <ProseSection heading="What is stored">
        <ul>
          <li>Each question you ask, and its trace: which passages were found, the time each step took and its cost.</li>
          <li>These are deleted after 30 days.</li>
          <li>
            They are marked with a random id that your browser makes and keeps in its local storage. The Traces screen
            uses it to show you the questions asked from your browser and nobody else’s. The id holds no information
            about you.
          </li>
          <li>Whoever runs the demo can read what is stored in its database.</li>
        </ul>
      </ProseSection>

      <ProseSection heading="What stays in your browser">
        <p>
          Local storage holds the random id, the demo user you chose and your light or dark setting. Clearing this site’s
          data removes all three, and questions already asked will no longer show on your Traces screen. The site sets
          no cookies and runs no analytics or advertising.
        </p>
      </ProseSection>

      <ProseSection heading="Who else processes your questions">
        <ul>
          <li>
            <ProseLink href="https://www.anthropic.com/legal/privacy">Anthropic</ProseLink> writes the answers. It is
            sent your question and the passages found for it.
          </li>
          <li>
            <ProseLink href="https://www.voyageai.com/privacy">Voyage AI</ProseLink> turns your question into numbers
            (an embedding) so that matching passages can be found.
          </li>
        </ul>
        <p>
          The demo is hosted on Netlify (web pages), Render (answering service) and Supabase (database). Like any web
          host, they see your IP address and keep their own logs. The demo also limits how many questions each visitor
          can ask.
        </p>
      </ProseSection>

      <ProseSection heading="Contact">
        <p>
          Open an issue in the <ProseLink href={ISSUES_URL}>GitHub repository</ProseLink>. Issues are public, so leave
          personal details out.
        </p>
      </ProseSection>
    </ProsePage>
  );
}
