# Status

Last updated: 14 Dec 2026

Keep this page short and true. Only the PM edits it; workers log their work in `SESSIONS.md`.

## Where we are

- **Phase:** back end. M0 and S1 done; M1 and M2 built, their exit checks wait on the API keys.
- **Current milestone:** M3 Connect screens + Slack + tracing.
- **Scope:** cited document Q&A (web + Slack) with evals and tracing; details in `CLAUDE.md`.
- **Working mode (D15):** the PM runs the project to completion, approves screens and settles defaults; the owner is asked only for actions only they can take.

## Current task

| Task | Branch | Prompt issued | State |
|---|---|---|---|
| M1: schema, loaders, chunking, embeddings, hybrid search, CLI, corpus sources | `m1-ingest` | 14 Dec 2026 | merged (PR #6); exit check waits on the Voyage key |
| M2: answer pipeline, citation check, "I don't know", traces, API, 56-question eval | `m2-answers` | 14 Dec 2026 | in review: PM checks passed (ruff, 149 tests); real eval waits on both keys |
| M3a: connect the screens to the API | `m3-connect` | 14 Dec 2026 | prompted (built on `m2-answers`) |

States: prompted, in review, accepted, rejected.

## Done

- S1 Screens with invented data: all six screens (Ask, "I don't know", Documents, Evaluation, Traces, Settings) plus not-found and error pages, through one data layer with mocks. Steps 1 to 4 in PRs #2 to #5, merged 14 Dec 2026. PM checked every screen in the browser, light and dark, 1280 and 390 px (exit check, D15).
- M0 Setup: FastAPI `/health` on Postgres + pgvector, Alembic, docker compose, Next.js shell, CI for both halves. PR #1, merged 14 Dec 2026. PM ran the exit check locally.
- Brief, decisions, milestones and session log created. 14 Dec 2026.

## Next

1. M1 (worker). Built and tested with a fake embedder; the exit check (ingest the sample corpus, CLI search) needs the Voyage key.
2. M2 needs the Anthropic key.
3. M3 connects the screens to the API: replace hand-written `frontend/lib/api/types.ts` with generated types, fill in `http.ts`.

## Known issues

- **Production build has no data before M3.** `next build` does not read `.env.development`, so a deployed front end says the service is not connected until the API exists.
- **Settings defaults to confirm in M2 and M4:** the threshold scale (shown 0 to 1 on sample data) and that a document no group has been given is visible to nobody.

## Risks

- **Citation accuracy.** The project's value rests on quotes being exact; the verbatim check and evals must catch failures early (M2).
- **API cost during evals.** A 50+ question run with an LLM judge costs real money; keep CI to a small subset and log cost per run.

## Blocked on the owner

- Voyage AI key (needed for the M1 exit check) and Anthropic API key (needed for M2), put in `backend/.env` by the owner (never in chat).
- Slack test workspace (needed by M3).
