# Milestones

A milestone is done only when its exit check passes. When it does, tick it and add the date, for example `- [x] **M0 Setup** (done 12 Jan 2027)`.

- [x] **M0 Setup** (done 14 Dec 2026): monorepo layout (`backend/`, `frontend/`), uv project with FastAPI `/health`, Next.js app scaffold, docker compose with pgvector, ruff + pytest + ESLint + typecheck, GitHub Actions CI (backend with a pgvector service, frontend build), `.env.example`.
  *Exit: CI green on a PR; `docker compose up` plus `/health` return ok locally and the Next.js app runs.*
- [x] **S1 Screens with invented data** (done 14 Dec 2026): design tokens (type, colour, spacing, light/dark), then Ask, "I don't know", Documents, Evaluation, Traces and Settings screens, all reading through `frontend/lib/api` with mock data behind a dev flag. Built and reviewed one screen at a time.
  *Exit: every screen checked in the browser by the PM (the owner delegated approval, D15), light and dark, desktop and phone width.*
- [ ] **M1 Ingest + retrieval**: loaders (PDF with page numbers, Markdown/HTML, sitemap crawl), chunking with heading/page metadata, Voyage embeddings, `documents`/`chunks` schema with migrations, hybrid search.
  *Exit: ingest the sample corpus; a CLI query returns top chunks with document, page and passage.*
- [ ] **M2 Answers with citations + eval set**: answer endpoint with quoted passages and ids, verbatim quote check, "I don't know" path. Eval set of 50+ questions (answerable and unanswerable) scoring recall@k, MRR, answer accuracy (LLM judge + citation match) and refusal precision; `make eval` writes a report.
  *Exit: `make eval` runs in CI on a subset; the full run's numbers are in the README.*
- [ ] **M3 Connect screens + Slack + tracing**: swap Ask, Documents, Evaluation and Traces screens to the real API; upload triggers ingest with live progress; Slack bot answers mentions and DMs in threads with citations; traces recorded per question.
  *Exit: the owner asks the same question on the web and in Slack, gets cited answers, and sees both on the Traces screen.*
- [x] **M4 Stretch: freshness + permissions** (done 14 Dec 2026; exit checks run in CI, PR #10): content hashing, re-ingest of changed docs only, deletes removed, scheduled re-sync; per-user/group access filtered inside SQL; Settings screen connected. Google Drive loader if time allows.
  *Exit: editing a source doc changes the answer after a sync; a restricted user gets "I don't know" for a doc they cannot see (test in CI).*
- [ ] **M5 Showcase**: hosted demo, README with architecture diagram, eval table, cost/latency numbers and a short demo GIF.
  *Exit: a stranger can run it locally from the README, and the live demo link works.*

## Before launch

- [x] Favicon and app title (14 Dec 2026)
- [x] No template or "made with" credits left (checked 14 Dec 2026)
- [ ] README screenshots are real
- [x] Demo is rate-limited and uses only public documents (demo mode, D11; 14 Dec 2026)
