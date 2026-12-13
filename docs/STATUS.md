# Status

Last updated: 14 Dec 2026

Keep this page short and true. Only the PM edits it; workers log their work in `SESSIONS.md`.

## Where we are

- **Phase:** set-up. M0 worker prompted.
- **Current milestone:** M0 Setup, in progress. Next: S1 Screens with invented data.
- **Scope:** cited document Q&A (web + Slack) with evals and tracing; details in `CLAUDE.md`.

## Current task

| Task | Branch | Prompt issued | State |
|---|---|---|---|
| M0 Setup | `m0-setup` | 14 Dec 2026 | prompted |

States: prompted, in review, accepted, rejected.

## Done

- Brief, decisions, milestones and session log created. 14 Dec 2026.

## Next

1. M0 worker builds the skeleton and CI; PM verifies and merges.
2. S1 screens with invented data (no API keys needed). Keys needed from M1 on; owner adds them last.

## Known issues

- None yet.

## Risks

- **Citation accuracy.** The project's value rests on quotes being exact; the verbatim check and evals must catch failures early (M2).
- **API cost during evals.** A 50+ question run with an LLM judge costs real money; keep CI to a small subset and log cost per run.

## Blocked on the owner

- Anthropic API key and Voyage AI key, put in `backend/.env` by the owner (never in chat).
- Slack test workspace (needed by M3). Keys are needed from M1 on; the owner adds them last..
