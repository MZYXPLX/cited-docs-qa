# cited-docs-qa: project brief

A document Q&A assistant that answers only from a team's own documents, cites the exact passage each claim comes from, and says "I don't know" when the documents do not cover the question. Staff ask on a web page or in Slack. This is a public portfolio project: code quality, tests, the README and the web UI are all part of what is being shown.

Records (PM-owned; workers read, never edit): `docs/STATUS.md`, `docs/DECISIONS.md`, `docs/MILESTONES.md`. Workers log their sessions in `docs/SESSIONS.md`.

## Architecture

- `backend/`: Python 3.12, FastAPI, uv, pytest, ruff. Ingest (PDF with page numbers, Markdown/HTML, help-centre sitemap crawl), chunking, Voyage AI embeddings, Postgres 16 + pgvector, hybrid retrieval (vector + full-text, merged with RRF), answers from Claude, tracing, eval runner, Slack bot (Bolt, Socket Mode).
- `frontend/`: Next.js (App Router) + React + TypeScript, Tailwind, Radix primitives. API types generated from FastAPI's OpenAPI schema; never hand-written.
- `docker-compose.yml`: Postgres + pgvector (host port 5433) and the API, for local dev. CI uses a Postgres service container instead.
- `evals/`: fixed question set (answerable and unanswerable) and reports.

## Rules

1. **Grounded or silent.** Every answer sentence must be backed by a cited chunk. Each citation carries the chunk id, document, page or heading, and the exact quoted text. The server checks that every quote appears verbatim in its chunk before returning it; unsupported claims are removed or the answer becomes "I don't know".
2. **"I don't know" is a designed state**, triggered by low retrieval confidence or by the model finding no support. It shows the closest passages and why they were not enough.
3. **Access filtering happens inside the SQL query**, never after retrieval (M4).
4. **Every question is traced**: tokens, cost and latency per stage (embed, retrieve, generate, check) in the `traces` table.
5. **Evals are the scoreboard.** Changes to retrieval, prompts or chunking must be run against the eval set and the numbers reported in the PR.
6. **Frontend reads data through one data layer** (`frontend/lib/api`). Mock data exists only behind a dev flag, so swapping to the real API changes no screen. Until the API exists (S1), types live by hand in `frontend/lib/api/types.ts` only; M3 replaces that file with generated types.
7. **Secrets** live in `.env` (gitignored) and the host's secret store. Never commit or print keys. `.env.example` lists names only.
8. **Models:** Claude Haiku for answers by default (Sonnet selectable), Voyage for embeddings. Model ids live in config, not scattered in code.

## Design (frontend)

A reading tool, not a chatbot. Answer in a calm serif, numbered citation markers; clicking one opens a side panel with the source and the passage highlighted (the real page for PDFs). Metadata (file, page, cost, latency) in a small mono face. Neutral palette with one accent; light and dark themes. Follow the no-vibe-coded-look rules: no purple gradients, pill buttons, emoji icons, chat-bubble templates, fake metrics, em dashes in UI copy, or gimmicky scroll/cursor effects.

Screens: Ask, "I don't know" state, Documents (library, upload with per-file progress, last synced), Evaluation (score cards, per-question table), Traces (per-question cost/latency breakdown, p50/p95), Settings and access (stretch).

## Workflow

- Branch per task (`m1-ingest`, `s1-screens`). The PM does all git and GitHub work: creating branches, committing, pushing, opening and merging PRs. Workers edit files and run checks only; they never run git or gh. Report in five lines or fewer.
- Workers share the repo folder `C:\Claude Shenanigans\cited-docs-qa` with the PM, so they touch only the files their step names.
- Checks: backend `uv run ruff check`, `uv run pytest`; frontend `npm run lint`, `npm run typecheck`, `npm run build`.
- Writing: British spelling in UI copy and docs, plain words, no em dashes.
