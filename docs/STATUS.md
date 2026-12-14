# Status

Last updated: 14 Dec 2026

Keep this page short and true. Only the PM edits it; workers log their work in `SESSIONS.md`.

## Where we are

- **Phase:** back end. M0 and S1 done; M1 and M2 built, their exit checks wait on the API keys.
- **Current milestone:** M4 Freshness + permissions (M3 built; its exit check waits on keys and Slack).
- **Scope:** cited document Q&A (web + Slack) with evals and tracing; details in `CLAUDE.md`.
- **Working mode (D15):** the PM runs the project to completion, approves screens and settles defaults; the owner is asked only for actions only they can take.

## Current task

| Task | Branch | Prompt issued | State |
|---|---|---|---|
| M1: schema, loaders, chunking, embeddings, hybrid search, CLI, corpus sources | `m1-ingest` | 14 Dec 2026 | merged (PR #6); exit check waits on the Voyage key |
| M2: answer pipeline, citation check, "I don't know", traces, API, 56-question eval | `m2-answers` | 14 Dec 2026 | merged (PR #7); real eval waits on both keys |
| M3a: connect the screens to the API | `m3-connect` | 14 Dec 2026 | merged (PR #8) |
| M3b: Slack bot, passage links on the web page | `m3-slack` | 14 Dec 2026 | in review (PR #9): PM checks passed (ruff, 210 tests, front-end checks) |
| M4: freshness and access by group | `m4-access` | 14 Dec 2026 | merged (PR #10) |
| M5a: demo mode and deploy config (back end) | `m5-showcase` | 14 Dec 2026 | in review: PM checks passed (ruff, 264 tests) |
| M5b part 1: privacy, terms, footer, metadata, visitor id | `m5-showcase` | 14 Dec 2026 | in review: PM checks passed (front-end checks) |
| M5b part 2: demo-mode states on the screens | `m5-demo-screens` | 14 Dec 2026 | prompted |
| M5c: README showcase pass | `m5-demo-screens` | 14 Dec 2026 | prompted |

States: prompted, in review, accepted, rejected.

## Done

- M4 Freshness + permissions: access by group inside both retrieval queries, guarded passages, documents, traces, Slack and evals; demo user switcher; re-sync removes deleted sources. PR #10, merged 14 Dec 2026. Exit checks run in CI (restricted person gets "I don't know"; an edited document changes the answer after a sync).
- M1 to M3 built and merged (PRs #6 to #9): ingest and hybrid search, cited answers with verbatim checks, traces, 56-question eval, screens on the real API, Slack bot. Their exit checks wait on the owner's keys and Slack workspace.
- S1 Screens with invented data: all six screens (Ask, "I don't know", Documents, Evaluation, Traces, Settings) plus not-found and error pages, through one data layer with mocks. Steps 1 to 4 in PRs #2 to #5, merged 14 Dec 2026. PM checked every screen in the browser, light and dark, 1280 and 390 px (exit check, D15).
- M0 Setup: FastAPI `/health` on Postgres + pgvector, Alembic, docker compose, Next.js shell, CI for both halves. PR #1, merged 14 Dec 2026. PM ran the exit check locally.
- Brief, decisions, milestones and session log created. 14 Dec 2026.

## Next

1. M4 (worker): freshness and access by group (D12, D16).
2. M5: showcase, hosting, README, demo.
3. Exit checks for M1 to M3 once the owner adds the keys and a Slack workspace: real ingest and search, full eval with numbers in the README, the same question on the web and in Slack.

## Known issues

- **The API has no sign-in** (D12). It must not be exposed publicly until M5 adds an access gate.
- **Threshold 0.35 is uncalibrated** until a real eval run; the README explains the sweep.

## Risks

- **Citation accuracy.** The project's value rests on quotes being exact; the verbatim check and evals must catch failures early (M2).
- **API cost during evals.** A 50+ question run with an LLM judge costs real money; keep CI to a small subset and log cost per run.

## Blocked on the owner

- Voyage AI key (needed for the M1 exit check) and Anthropic API key (needed for M2), put in `backend/.env` by the owner (never in chat).
- Slack test workspace (needed by M3).
