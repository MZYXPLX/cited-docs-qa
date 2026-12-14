# Status

Last updated: 14 Dec 2026

Keep this page short and true. Only the PM edits it; workers log their work in `SESSIONS.md`.

## Where we are

- **Phase:** screens first. M0 done; S1 steps 1 and 2 merged.
- **Current milestone:** S1 Screens with invented data, step 3 of 4. Next: M1 Ingest + retrieval.
- **Scope:** cited document Q&A (web + Slack) with evals and tracing; details in `CLAUDE.md`.
- **Working mode (D15):** the PM runs the project to completion, approves screens and settles defaults; the owner is asked only for actions only they can take.

## Current task

| Task | Branch | Prompt issued | State |
|---|---|---|---|
| S1 step 3: Evaluation and Traces screens | `s1-evaluation` | 14 Dec 2026 | prompted |

States: prompted, in review, accepted, rejected.

S1 steps: 1) tokens, shell, data layer, Ask, "I don't know"; 2) Documents; 3) Evaluation and Traces; 4) Settings and access, phone width and dark theme pass. The PM checks each step in the browser (D15).

## Done

- S1 step 2: Documents screen (library, upload with progress and retry, help-centre sync, detail panel); shared SidePanel. PR #3, merged 14 Dec 2026. PM checked it in the browser.
- S1 step 1: design tokens, app shell, data layer with mocks, Ask screen with source panel, "I don't know" state. PR #2, merged 14 Dec 2026. PM checked it in the browser: light and dark, 1280 and 390 px, no console errors.
- M0 Setup: FastAPI `/health` on Postgres + pgvector, Alembic, docker compose, Next.js shell, CI for both halves. PR #1, merged 14 Dec 2026. PM ran the exit check locally.
- Brief, decisions, milestones and session log created. 14 Dec 2026.

## Next

1. S1 steps 3 and 4, one worker each.
2. M1 needs the Voyage key; M2 needs the Anthropic key. The owner adds both; workers build against fakes until then.

## Known issues

- **Production build has no data before M3.** `next build` does not read `.env.development`, so a deployed front end says the service is not connected until the API exists. Matters only if the front end is deployed before M3.

## Risks

- **Citation accuracy.** The project's value rests on quotes being exact; the verbatim check and evals must catch failures early (M2).
- **API cost during evals.** A 50+ question run with an LLM judge costs real money; keep CI to a small subset and log cost per run.

## Blocked on the owner

- Voyage AI key (needed for M1) and Anthropic API key (needed for M2), put in `backend/.env` by the owner (never in chat).
- Slack test workspace (needed by M3).
