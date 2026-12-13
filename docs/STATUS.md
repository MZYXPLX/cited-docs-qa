# Status

Last updated: 14 Dec 2026

Keep this page short and true. Only the PM edits it; workers log their work in `SESSIONS.md`.

## Where we are

- **Phase:** set-up. Brief and records written; no code yet.
- **Current milestone:** M0 Setup, not started. Next: S1 Screens with invented data.
- **Scope:** cited document Q&A (web + Slack) with evals and tracing; details in `CLAUDE.md`.

## Current task

| Task | Branch | Prompt issued | State |
|---|---|---|---|
| M0 Setup | `m0-setup` | not yet | waiting on owner set-up |

States: prompted, in review, accepted, rejected.

## Done

- Brief, decisions, milestones and session log created. 14 Dec 2026.

## Next

1. Owner installs Python 3.12 and uv, and gets Anthropic and Voyage API keys.
2. PM starts the M0 worker (Sonnet class).

## Known issues

- None yet.

## Risks

- **Citation accuracy.** The project's value rests on quotes being exact; the verbatim check and evals must catch failures early (M2).
- **API cost during evals.** A 50+ question run with an LLM judge costs real money; keep CI to a small subset and log cost per run.

## Blocked on the owner

- Python 3.12 and uv installed.
- Anthropic API key and Voyage AI key, put in `backend/.env` by the owner (never in chat).
- Slack test workspace (needed by M3).
