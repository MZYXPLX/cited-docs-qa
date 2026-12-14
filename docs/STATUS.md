# Status

Last updated: 14 Dec 2026

Keep this page short and true. Only the PM edits it; workers log their work in `SESSIONS.md`.

## Where we are

- **Phase:** build complete once PR #12 merges. M0, S1 and M4 done; M1, M2, M3 and M5 built, and their exit checks wait on the owner (keys, Slack, hosting accounts).
- **Current milestone:** M5 Showcase: deploy, real eval numbers, README screenshots.
- **Scope:** cited document Q&A (web + Slack) with evals and tracing; details in `CLAUDE.md`.
- **Working mode (D15):** the PM runs the project to completion, approves screens and settles defaults; the owner is asked only for actions only they can take.

## Current task

| Task | Branch | Prompt issued | State |
|---|---|---|---|
| M1 to M4 | `m1-ingest` to `m4-access` | 14 Dec 2026 | merged (PRs #6 to #10) |
| M5a + M5b part 1: demo mode, deploy config, privacy, terms, metadata | `m5-showcase` | 14 Dec 2026 | merged (PR #11) |
| M5b part 2 + M5c: demo-mode screens, README, licence | `m5-demo-screens` | 14 Dec 2026 | in review (PR #12): PM checks passed (ruff, 272 tests, front-end checks, browser, diagram on GitHub) |

States: prompted, in review, accepted, rejected.

## Done

- M4 Freshness + permissions: access by group inside both retrieval queries, guarded passages, documents, traces, Slack and evals; demo user switcher; re-sync removes deleted sources. PR #10, merged 14 Dec 2026. Exit checks run in CI (restricted person gets "I don't know"; an edited document changes the answer after a sync).
- M1 to M3 built and merged (PRs #6 to #9): ingest and hybrid search, cited answers with verbatim checks, traces, 56-question eval, screens on the real API, Slack bot. Their exit checks wait on the owner's keys and Slack workspace.
- S1 Screens with invented data: all six screens (Ask, "I don't know", Documents, Evaluation, Traces, Settings) plus not-found and error pages, through one data layer with mocks. Steps 1 to 4 in PRs #2 to #5, merged 14 Dec 2026. PM checked every screen in the browser, light and dark, 1280 and 390 px (exit check, D15).
- M0 Setup: FastAPI `/health` on Postgres + pgvector, Alembic, docker compose, Next.js shell, CI for both halves. PR #1, merged 14 Dec 2026. PM ran the exit check locally.
- Brief, decisions, milestones and session log created. 14 Dec 2026.

## Next

Once the owner has added the keys (PM does the rest):
1. M1 exit: `cited fetch`, `cited ingest`, CLI searches with real embeddings.
2. M2 exit: full eval, threshold picked from the sweep, `cited eval --update-readme`, numbers committed.
3. M3 exit (needs the Slack app): the same question on the web and in Slack, both in Traces.
4. M5 exit (needs Supabase, Render, Netlify accounts): deploy per the README, `cited seed-demo`, live demo line in the README, real screenshots or a GIF, a clean-clone run of the quickstart.

## Known issues

- **No sign-in** (D12): local copies trust the demo person header. The public copy must run with `DEMO_MODE` on (D11), which `render.yaml` sets.
- **Threshold 0.35 is uncalibrated** until a real eval run; the README explains the sweep.
- **Documents ingested before M4** are not removed when their source goes until their folder or sitemap is ingested again.

## Risks

- **Citation accuracy.** The project's value rests on quotes being exact; the verbatim check and evals must catch failures early (M2).
- **API cost during evals.** A 50+ question run with an LLM judge costs real money; keep CI to a small subset and log cost per run.

## Blocked on the owner

- Voyage AI key and Anthropic API key in `backend/.env` (never in chat). Unblocks M1 and M2 exits.
- Slack app made from `slack/manifest.yaml`, tokens in `backend/.env`. Unblocks M3 exit.
- Free accounts on Supabase, Render and Netlify (README, "Deploying the demo"). Unblocks M5 exit. A custom domain is optional and the owner's call.
