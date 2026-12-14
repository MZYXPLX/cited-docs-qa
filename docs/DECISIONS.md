# Decisions

**Confirmed** means the owner chose it. **Default** means a working assumption: build on it only after the owner confirms, or when the milestone that needs it arrives and the owner has been asked.

To change a decision, edit its row. If it changes a rule, update `CLAUDE.md` in the same commit.

## Confirmed

| ID | Decision | Confirmed |
|---|---|---|
| D1 | Back end in Python 3.12 + FastAPI (uv, pytest, ruff). Front end in Next.js + React + TypeScript, Tailwind, Radix; API types generated from OpenAPI. The front end is the only visual interface, so it gets a real framework. | 14 Dec 2026 |
| D2 | Postgres 16 + pgvector in local Docker for dev and CI; hosted Supabase only for the live demo (M5). | 14 Dec 2026 |
| D3 | Claude for answers (Haiku default, Sonnet selectable) and Voyage AI for embeddings. Keys in `.env`, set by the owner. | 14 Dec 2026 |
| D4 | Repo `MZYXPLX/cited-docs-qa`, public from the start. | 14 Dec 2026 |
| D5 | Hybrid retrieval (pgvector cosine + Postgres full-text, merged with RRF) with a confidence threshold that produces "I don't know". | 14 Dec 2026 |
| D6 | Core sources: PDF, Markdown/HTML, help-centre sitemap crawl. Google Drive is a stretch goal. | 14 Dec 2026 |
| D7 | Tracing in our own `traces` table plus a Traces screen; Langfuse export optional later. | 14 Dec 2026 |
| D8 | Public-facing, so the no-vibe-coded-look rules apply to the UI and README. | 14 Dec 2026 |
| D9 | Screens first: all screens built with invented data (milestone S1) and approved by the owner before retrieval work. | 14 Dec 2026 |
| D13 | The PM makes repo decisions and does all git and GitHub work (branches, commits, pushes, PRs, merges, squash-merge into `main`). Workers edit files only. | 14 Dec 2026 |
| D10 | Sample corpus: GOV.UK guidance (OGL v3.0) in place of a handbook, GitLab docs (CC BY-SA 4.0) as the help centre, HSE leaflets as the PDFs. The GitLab handbook is out (All Rights Reserved). Files are not committed: `cited fetch` downloads them and checks each against a sha256 in `evals/corpus/sources.toml`, so evals stay repeatable. (PM, under D15.) | 14 Dec 2026 |
| D14 | Product name in the app is "Cited Docs"; the invented sample company is "Corvale Freight". (PM, under D15.) | 14 Dec 2026 |
| D15 | The PM runs the project to completion: approves screens, settles defaults and records them here. The owner is asked only for actions only they can take (API keys, accounts, Slack workspace, hosting sign-ups). A new worker session per task, started without asking; the owner deletes finished sessions. | 14 Dec 2026 |
| D12 | No real sign-in. The web page has a demo user switcher (sample people in different groups, one admin), clearly labelled as a demo, not authentication. Slack users map to demo people by Slack user id; an unmapped Slack user gets the "Everyone" group only. The hosted demo (M5) is protected by demo mode instead (D11): no changes, rate limits and a daily spend cap. (PM, under D15.) | 14 Dec 2026 |
| D11 | Hosting on free tiers: front end on Netlify at `cited-docs-qa.netlify.app` (owner's choice, replacing Vercel, 14 Dec 2026), API on Render at `cited-docs-qa-api.onrender.com` (Docker; it sleeps when idle, so the first question can take a minute), Postgres + pgvector on Supabase. The hosted demo runs in demo mode: no uploads, syncs or settings changes; rate limits per visitor and a daily spend cap; a visitor sees only traces of their own questions; demo traces deleted after 30 days. The Slack bot is shown locally and in the README, not hosted (Socket Mode needs an always-on process). (PM, under D15.) | 14 Dec 2026 |
| D17 | Code under the MIT licence, held by the GitHub account name. The sample corpus is not covered: it keeps its own licences (D10) and is not in the repository. (PM, under D15.) | 14 Dec 2026 |
| D16 | Access by group: a person sees a document only if they share a group with it. New documents join "Everyone" unless given other groups. A document with no group is visible to nobody (fail closed). Only the admin may change groups or settings. The filter runs inside both retrieval queries (rule 3) and also guards passages, documents, traces and "I don't know" suggestions. Answer threshold is shown 0 to 1 (cosine similarity). (PM, under D15.) | 14 Dec 2026 |

## Defaults awaiting confirmation

| ID | Decision | Default | Needed by |
|---|---|---|---|
## Rejected or superseded

| ID | Decision | Why |
|---|---|---|
| D1a | Plain HTML + HTMX served by FastAPI | Superseded by D1: the web page is the only visual interface and must look polished. |
