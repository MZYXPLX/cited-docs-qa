# Status

Last updated: 14 Dec 2026

Keep this page short and true. Only the PM edits it; workers log their work in `SESSIONS.md`.

## Where we are

- **Phase:** screens first. M0 done; S1 started.
- **Current milestone:** S1 Screens with invented data, step 1 of 4. Next: M1 Ingest + retrieval.
- **Scope:** cited document Q&A (web + Slack) with evals and tracing; details in `CLAUDE.md`.

## Current task

| Task | Branch | Prompt issued | State |
|---|---|---|---|
| S1 step 1: design tokens, app shell, data layer, Ask and "I don't know" | `s1-screens` | 14 Dec 2026 | in review: PM checks passed, waiting on the owner's approval of the look |

States: prompted, in review, accepted, rejected.

S1 steps: 1) tokens, shell, data layer, Ask, "I don't know"; 2) Documents; 3) Evaluation and Traces; 4) Settings and access, phone width and dark theme pass. The owner approves each step in the browser.

## Done

- M0 Setup: FastAPI `/health` on Postgres + pgvector, Alembic, docker compose, Next.js shell, CI for both halves. PR #1, merged 14 Dec 2026. PM ran the exit check locally.
- Brief, decisions, milestones and session log created. 14 Dec 2026.

## Next

1. S1 step 1: the owner approves the look (pull request open). On approval, merge and start step 2 (Documents). Step 2 also hides the Next.js dev badge (`devIndicators: false`), which covers a corner of the phone sheet.
2. S1 steps 2 to 4.
3. M1 needs the Voyage key; M2 needs the Anthropic key. The owner adds both last; workers build against fakes until then.

## Known issues

- **Typecheck on a clean checkout.** `tsc --noEmit` could not see Next.js generated route types; fixed on `s1-screens` by `next typegen && tsc --noEmit` (closes on merge).
- **Production build has no data before M3.** `next build` does not read `.env.development`, so a deployed front end says the service is not connected until the API exists. Matters only if the front end is deployed before M3.

## Risks

- **Citation accuracy.** The project's value rests on quotes being exact; the verbatim check and evals must catch failures early (M2).
- **API cost during evals.** A 50+ question run with an LLM judge costs real money; keep CI to a small subset and log cost per run.

## Blocked on the owner

- Anthropic API key and Voyage AI key, put in `backend/.env` by the owner (never in chat). Needed from M1 on; the owner adds them last.
- Slack test workspace (needed by M3).
