import type { Metadata } from "next";
import Link from "next/link";
import { ProseLink, ProsePage, ProseSection } from "@/components/shell/prose";
import { CC_BY_SA_URL, ISSUES_URL, OGL_URL } from "@/lib/site";

export const metadata: Metadata = {
  title: "Terms",
  description: "Terms for using the Cited Docs demo, and the licences of its sample documents.",
};

export default function TermsPage() {
  return (
    <ProsePage
      title="Terms"
      summary="Cited Docs is a free demonstration of a portfolio project. Try it, but do not rely on it."
      updated="14 December 2026"
    >
      <ProseSection heading="Using the demo">
        <ul>
          <li>Do not put personal or confidential information into a question.</li>
          <li>Do not try to get round its limits, disrupt it or use it to harm others.</li>
          <li>It may be slow, limited, changed or switched off at any time, without notice.</li>
        </ul>
      </ProseSection>

      <ProseSection heading="No warranty">
        <p>
          The demo is provided as it is, with no warranty of any kind. An answer can be wrong or incomplete even when it
          quotes a passage, so read the passage and then the publisher’s current page. Nothing here is legal, safety,
          employment or other professional advice. As far as the law allows, the person who runs the demo accepts no
          liability for loss caused by relying on it.
        </p>
      </ProseSection>

      <ProseSection heading="Sample documents">
        <p>
          The demo answers from copies of public documents taken on 14 December 2026. The publishers may have changed
          them since. Web pages are shown with navigation, images and styling removed. The company and the people in the
          demo are invented. None of the publishers below is connected with this project or endorses it.
        </p>
        <ul>
          <li>
            Contains public sector information from <ProseLink href="https://www.gov.uk/">GOV.UK</ProseLink> licensed
            under the <ProseLink href={OGL_URL}>Open Government Licence v3.0</ProseLink>.
          </li>
          <li>
            Contains public sector information published by the{" "}
            <ProseLink href="https://www.hse.gov.uk/">Health and Safety Executive</ProseLink> and licensed under the{" "}
            <ProseLink href={OGL_URL}>Open Government Licence v3.0</ProseLink>.
          </li>
          <li>
            <ProseLink href="https://docs.gitlab.com/">GitLab Docs</ProseLink> by GitLab, licensed under{" "}
            <ProseLink href={CC_BY_SA_URL}>CC BY-SA 4.0</ProseLink>. The reduced copies used here are shared under the
            same licence.
          </li>
        </ul>
      </ProseSection>

      <ProseSection heading="Your data">
        <p>
          The{" "}
          <Link href="/privacy" className="rounded-sm text-accent underline underline-offset-2">
            privacy page
          </Link>{" "}
          says what is stored and who processes it.
        </p>
      </ProseSection>

      <ProseSection heading="Contact">
        <p>
          Open an issue in the <ProseLink href={ISSUES_URL}>GitHub repository</ProseLink>.
        </p>
      </ProseSection>
    </ProsePage>
  );
}
