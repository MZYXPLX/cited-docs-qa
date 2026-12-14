# Sessions

One entry per working session, newest first. Workers add theirs on their branch at the end of each session.

## 14 Dec 2026: front-end hosting moved to Netlify, worker

- **Did:** added `netlify.toml` (base `frontend`, publish `.next`, Node 24, the API's address for production builds; no plugin package). `metadataBase` in `app/layout.tsx` comes from Netlify's `URL`. Render service renamed `cited-docs-qa-api`. README, front-end README, privacy page and `frontend/.gitignore` now say Netlify.
- **Checked:** lint, typecheck, build, `check:api`; `netlify.toml` parses. A build with `URL` set gives the share image the `netlify.app` address, a plain build gives `localhost:3000`.
- **Not checked:** no Netlify or Render deploy. Netlify's docs promise Next.js 13.5 onwards but do not name 16.5; Render's do not say exactly how the service name becomes the address.
- **Stopped at:** branch `netlify-hosting`, not committed. Next step: PM review.
- **For the PM:** after the first deploy, set the project name in Netlify and deploy again, or the share image keeps the first address (README step 5).

## 14 Dec 2026: M5c README showcase pass, worker

- **Did:** rewrote `README.md` (what it is, a Mermaid request path, design choices, evals block, keyless and keyed quickstarts; Slack and "Deploying the demo" kept, now collapsed). Command, setting and route reference moved to the new `docs/architecture.md`. New `cited eval --update-readme` writes the newest finished, full, real-model report between two marker comments, with no keys or database; a test fails if the README and the reports differ. `read_reports` now serves both it and `GET /eval/runs`.
- **Checked:** `ruff check`, `ruff format --check`, `pytest` (272 passed). From a clean copy of the folder with its own throwaway database: every keyless README command, including `npm ci`, `npm run dev` (asked a question in the browser), the front-end checks, the smoke eval, and `docker compose up --build`.
- **Not checked:** `git clone` (workers run no git); the Mermaid diagram has not been rendered (the check in the browser was refused), so look at it on the pull request; nothing that needs a key or a Slack workspace.
- **Stopped at:** branch `m5-demo-screens`, not committed. Database stopped. Next step: PM review.
- **For the PM:** fill in the live demo line (an HTML comment near the top of the README). The README is about 870 words outside code and collapsed parts: the pitch takes about two minutes, the quickstart more. `VOYAGE_API_URL` is missing from `backend/.env.example`. The repository has no licence file, which is the owner's choice.

## 14 Dec 2026: M5b part 2, demo-mode states on the screens, worker

- **Did:** `getAbout` in the data layer (`lib/api`, real and sample). In demo mode Documents has no upload zone or Sync button, and Settings is read only for everyone, group ticks included, each with one note linking to the root README's "Run locally". The demo user switcher still works. A 429 from `POST /ask` shows the server's words in a calm notice, keeps the question in the box, and with `Retry-After` holds the Ask button and the example questions until then. No screen shows a status code.
- **Sample data:** `NEXT_PUBLIC_MOCK_DEMO=1` (in `.env.development.local`) behaves as the demo, with a limit of 3 questions a minute.
- **Checked:** lint, typecheck, build. In the browser on sample data: demo mode on for Documents, Settings and Ask (simulated 429, and the button coming back) in light and dark at 1280 and 390 px; demo mode off at 1280 light and 390 dark; no sideways scroll at 390.
- **Not checked:** nothing against a running API.
- **Stopped at:** branch `m5-demo-screens`, not committed. Next step: PM review.
- **For the PM, to do (back end):** add `expose_headers=["Retry-After"]` to the CORS middleware in `backend/app/main.py`. Without it a browser cannot read the header from another origin, so against the real API the notice shows but the Ask button never waits.
- **For the PM, note:** until `/about` answers, Documents briefly shows its usual controls; the API still refuses the writes. The env table in `frontend/README.md` does not list `NEXT_PUBLIC_MOCK_DEMO` (READMEs left alone).

## 14 Dec 2026: M5a demo mode and deploy config, back end, worker

- **Did, demo mode (`DEMO_MODE`, off by default; `app/demo.py`):** every write but `POST /ask` is refused with 403 (in the middleware, so a new route is closed until opened, and an upload is refused before it is read). `POST /ask` refuses with 429 a question over 400 characters, past 10 per visitor or 60 in all per 10 minutes (with `Retry-After`), or once the day's traces (UTC, every channel) reach 1 dollar; limits are `DEMO_*` settings. Migration `0006` adds `traces.visitor_id` from `X-Visitor-Id`; in demo mode the trace list, summary and detail show only that visitor's, never eval, and the administrator sees no more. Traces older than 30 days are deleted **at start-up and every 6 hours while the API runs** (no `cited prune`). `GET /about` returns `demoMode`, `writesEnabled`, `repositoryUrl`.
- **Did, deploy:** `render.yaml`; `backend/Dockerfile` now builds from the repository root (so the image has the example questions and eval reports) and takes `PORT`, with its ignore list in `backend/Dockerfile.dockerignore`; `docker-compose.yml` follows; `cited seed-demo` (the two drivers' hours pages are for Drivers only); a `postgresql://` address is accepted; CI builds and runs the image; README "Deploying the demo"; `.env.example` (names only); types regenerated (`lib/api/types.ts`). CORS origins already came from `CORS_ORIGINS`; the visitor header is now allowed.
- **Checked:** `ruff check`, `ruff format --check`, `pytest` (264 passed, new: `test_demo.py`), `check:api`, typecheck. Built the image and ran it in demo mode with `PORT=10000` against a throwaway database with `vector` in an `extensions` schema, as Supabase has it: migrations, `/health`, `/about`, seed (22 documents, Tom sees 20), asking, own traces only, 403s, CORS preflight. Not root, no dev tools. Database dropped, image removed, database stopped.
- **Not checked:** nothing has been deployed; `render.yaml` only parses; Supabase, Render and Vercel menu names come from their docs or memory, not from a signed-in dashboard; CI has not run; no real Claude or Voyage calls.
- **Stopped at:** branch `m5-showcase`, not committed. Next step: PM review.
- **For the PM, choices to review:**
  - `render.yaml` writes one value, `DEMO_MODE: "true"`, against "names only": a forgotten box would expose every write. All other variables are names.
  - The visitor limit is on the id the browser sends, not the address: Render does not document which header carries the client's address. The all-visitors limit and the daily cap hold against new ids.
  - In demo mode a per-question `model` other than the saved one is refused (403), so a visitor cannot pick the dearer model. The page does not send one.
  - D12 also speaks of an "access gate" for the hosted demo. None was asked for here or built; demo mode is what stands between the public and the API.
- **For the PM, to do:** delete `backend/.dockerignore`, which no build reads any more.

## 14 Dec 2026: M5b part 1, front-end pages and metadata for the demo, worker

- **Did:** `/privacy` and `/terms` (`components/shell/prose.tsx`); a footer on every page with both, the repository and the corpus credit line; a title and description per page, Open Graph and Twitter tags, a share image drawn at build time (`app/opengraph-image.tsx`) and a favicon with a dark variant; a random visitor id kept in local storage and sent as `X-Visitor-Id` with every request (`lib/api/visitor.ts`, `http.ts`); `frontend/README.md` with the Vercel settings.
- **Checked:** lint, typecheck and build pass. In the browser: both new pages and the footer at 1280 and 390 px in light and dark, no sideways scroll, the footer on all five screens, both favicon variants. With mocks switched off for a moment (a temporary `.env.development.local`, deleted): no "Sample data" note anywhere and the same visitor id on every request. The production build loads no env file. Server stopped.
- **Not checked:** the header against a running API; a production server (only its build); the share image on a real social site; Vercel.
- **Stopped at:** branch `m5-showcase`, not committed. Next step: PM review, then part 2 (demo-mode states).
- **For the PM, choices to review:**
  - The privacy page also names Vercel, Render and Supabase (D11) and says the demo's owner can read what is stored. It should be read against the finished demo mode.
  - The share image quotes one sentence of GOV.UK's "Holiday entitlement", word for word, with its licence.
  - The build now fetches the share image's fonts from Google Fonts, as `next/font` already does.
  - No custom domain (in the pre-launch checklist): that needs the owner.

## 14 Dec 2026: M4 access by group and freshness, worker

- **Did, access (D12, D16):** migration `0005_access` (groups, people, person_groups, document_groups, seeds for Everyone plus four Corvale Freight groups, five demo people with Mei Foster as administrator, a service person for the eval and CLI; existing documents join Everyone; `traces.person_id`, `documents.origin`, `documents.updated_at`). `app/access.py` holds the reader, the `X-Demo-Person` dependency and the admin check. The group filter is an EXISTS inside both search queries (vector, with the HNSW iterative scan kept, and full text). Guarded: `/passages/{id}` (404, same reply as a missing one), documents and chunks, the Ask overview, traces list, summary and detail (own only, admin all; stored snapshots drop documents the person can no longer read), "I don't know" suggestions, Slack (`cited people --link`; unlinked users read Everyone), eval and CLI (service person; `--as`, `--group`). Admin-only with 403: `PUT /settings`, `PUT /access/documents/{id}`, upload with `groups`. New `GET /people`.
- **Did, freshness:** re-ingest of a folder or sitemap removes documents no longer listed, with their chunks (outcome "removed"); unchanged ones skipped by hash; `updated_at` moves only when the text changes. **Scheduled sync runs as a loop in the API process** (`HELP_CENTRE_SYNC_MINUTES`, 0 = off), skipping a turn while a sync runs. Help centre reports removed pages.
- **Did, front end:** header **Demo user** menu (labelled as sample people, not accounts; default Sam), the header on every request, page content starts afresh on a switch; Settings read only for non-admins with a calm note; Access on real data (admin ticks groups per document, saved at once, warning for no group; View as for admin); Documents shows "Text changed" and last synced; Traces says whose questions are listed. Mocks follow the same people. README, `.env.example` (names only) and CI (separate "M4 exit checks" step) updated; types regenerated.
- **Checked:** backend `ruff check`, `ruff format --check`, `pytest` (236 passed, new: `test_access.py`, `test_freshness.py`, `test_exit_checks.py`); frontend `check:api`, lint, typecheck, build. In the browser on the real API with the stand-ins: Mei answered the holiday question from the handbook; she moved the handbook from Everyone to Depot managers (the no-group warning showed on the way); as Sam the handbook left Documents and the same question gave "I don't know" with only scanner passages; Sam's Settings was read only; Sam's Traces listed only his question; Sam got 404 for Mei's trace and the handbook passage and 403 for saving settings. Phone width checked. Servers stopped, throwaway database dropped, temporary `.env.development.local` deleted, database stopped.
- **Not checked:** CI has not run; no real Slack, Claude or Voyage calls; the scheduled sync only in tests, not against a live sitemap; the browser with sample data and the light theme.
- **Stopped at:** branch `m4-access`, not committed. Next step: PM review.
- **For the PM, choices to review:**
  - The administrator is in every group, so its search and library follow groups like anyone's. A document with no group is hidden from the administrator too, except on the Access screen, so it can be given a group again.
  - Anyone may upload (the file joins Everyone); only the administrator may choose groups. Ingesting again without groups keeps a document's groups; with groups, replaces them.
  - A sitemap removes nothing unless it was listed in full; pages past the page limit are kept. Two syncs of one sitemap under different prefixes keep separate origins, so neither removes the other's pages.
  - `GET /people` also returns the groups, for the switcher's menu.
  - Process slip: once, early on, `app/schemas.py` was edited with a script run through Bash, not Write/Edit. The content is as intended.
- **For the PM, follow-ups (not done):**
  - Documents ingested before M4 have no origin until their folder or sitemap is ingested again, so a source removed before then is not cleaned up.
- **Review fix, uploads (same day):** an upload replaces an earlier upload of the same name only if the person may read it (the administrator: any, even one with no group); the replaced document keeps its groups. Otherwise the upload becomes a document of its own, stored as `upload/<random key>/<name>` and shown as the name alone, exactly as a new name would be, so a hidden document is neither changed nor revealed (not even by an "already up to date" reply for the same text). Chosen over keying by person because the person's later uploads of that name then find their own copy by the same rule. In `api_library._upload_source`; three tests in `test_access.py`; README row updated. Backend ruff, format and pytest re-run; front end untouched. Edits by Write/Edit only.

## 14 Dec 2026: M3 front-end follow-ups (passage links, Slack copy), worker

- **Did:** the Ask screen reads `?passage=<chunk id>` and opens the source panel for it, with a message of its own when the passage is gone (`components/ask/linked-passage.tsx`, `source-panel.tsx`, `ask-screen.tsx`); the data layer now throws `NotFoundError` for a missing passage (`lib/api/errors.ts`, `http.ts`, mocks); the Settings Slack card says both tokens are set, or points to the README's "Slack".
- **Checked:** lint, typecheck and build pass. In the browser with sample data: a linked passage and a missing one (desktop light, phone dark), Escape and focus, the parameter leaving the address on close, a citation opened as before, and both Slack states (the connected one by flipping the mock for a moment, then reverted). No console or server errors. Server stopped.
- **Not checked:** the real API (so not its 404 and 422 replies), and no link followed from Slack itself.
- **Stopped at:** branch `m3-slack`, not committed. Next step: PM review.
- **For the PM, choices to review:**
  - A link carries only the chunk id, so the whole passage is highlighted, not the quoted words.
  - Closing a linked passage puts focus at the top of the content, as no control on the page opened it.

## 14 Dec 2026: M3b Slack bot, worker

- **Did:** `cited slack` (`app/slack_bot.py`, Bolt for Python in Socket Mode) and its Block Kit replies (`app/slack_blocks.py`); `slack/manifest.yaml`; `WEB_BASE_URL` in the config; `/connections` reports Slack connected when both tokens are set; README "Slack"; tests in `tests/test_slack.py`. New dependency: `slack-bolt`. No migration, no CI change, no front-end change.
- **Checked:** `ruff check`, `ruff format --check` and `pytest` (210 tests) pass; `uv lock --check` passes. The tests run events through Bolt itself with a fake Slack in place of its HTTP calls. `cited slack` without tokens names both and exits. Database stopped.
- **Not checked:** nothing has reached real Slack: the manifest has not been imported, the Socket Mode connection has not been made and no reply has been seen in a Slack client. No real Claude or Voyage calls. CI has not run.
- **Stopped at:** branch `m3-slack`, not committed. Next step: PM review, then the owner's Slack set-up.
- **For the PM, front-end follow-ups (outside this task):**
  - Slack sources link to `<WEB_BASE_URL>/?passage=<chunk id>`, which the Ask screen does not read yet. It needs to fetch `GET /passages/{id}` and open the source panel.
  - The Settings Slack card says "Connecting is not available yet" when the tokens are missing, which is now stale. "Connected" means both tokens are set, not that the bot is running.
- **For the PM, choices to review:**
  - A message is answered once however often it is delivered, keyed by channel and timestamp and held in memory (the last 1000). Editing a question does not ask it again.
  - Other bots, edits and channel messages without a mention are ignored.
  - Text from documents, the model and the person goes into plain-text and rich-text elements, so it cannot ping or link. Quotes are cut at 300 characters.
  - Credit lines for the sample documents are shown under the sources, as `cited ask` prints them.
  - Added beyond the brief: `cited slack --fake`, to try the Slack set-up without AI keys.
  - There is no access control yet, so anyone in the workspace can ask about every document.
- **Needs the owner, in Slack** (a test workspace where they may install apps):
  1. <https://api.slack.com/apps>, **Create New App**, **From a manifest**, pick the workspace, paste `slack/manifest.yaml`, **Create**.
  2. **Install App**, install to the workspace; copy the **Bot User OAuth Token** (`xoxb-`).
  3. **Basic Information**, **App-Level Tokens**, **Generate Token and Scopes**, add `connections:write`, generate; copy the token (`xapp-`).
  4. Put them in `backend/.env` as `SLACK_BOT_TOKEN` and `SLACK_APP_TOKEN` (never in chat); optionally `WEB_BASE_URL=http://localhost:3000`.
  5. From `backend/`: `docker compose up -d db`, `uv run alembic upgrade head`, ingest documents, `uv run cited slack` (add `--fake` if the AI keys are not there yet, with documents ingested by `cited --embedder fake ingest ...`).
  6. In Slack: send **Cited Docs** a direct message, then `/invite @Cited Docs` to a channel and mention it. Both should reply in a thread, and both questions should show as Slack on the Traces screen.

## 14 Dec 2026: M3a screens on the real API, worker

- **Did:** routes for everything the screens show (`api_library.py`, `api_evals.py`, `api_settings.py`, the trace summary in `api.py` and `stats.py`); migration `0004` (`answer_settings`); upload through the M1 ingest path with indexing in the background; help-centre sync as a background job (`sync.py`); CORS and an origin check (`main.py`); `frontend/lib/api/types.ts` generated from the OpenAPI schema (`npm run gen:api` and `check:api`, `make gen-api`, a CI step); `http.ts`; the client contract moved to `client.ts`; README and `.env.example`. New dependencies: `python-multipart`, `openapi-typescript`. Stage times are now rounded up, so a stage that ran never reads 0 ("not run").
- **Screen changes, look kept:** `cli`, `eval` and `error` in Traces; a help centre with no address or no sync yet; an empty question list; the access note says nothing is enforced; eval scores are compared only between runs of the same mode and subset, and stand-in runs are labelled; a wider chart margin so "0.25 s" fits.
- **Checked:** `ruff check`, `ruff format --check` and `pytest` (184 tests) pass with the database up; `check:api`, lint, typecheck and build pass. In the browser, with the fake embedder and answerer on a throwaway database: a cited answer and its source panel, "I don't know", an upload (one good file, one damaged PDF), traces and the trace panel, saving settings, the eval reports, and the messages shown while the API is down. Servers stopped; throwaway database dropped; Postgres stopped.
- **Not checked:** real Claude or Voyage calls; a sync against a real help centre (mocked transport only); CI, including the new uv step in the front-end job; `make gen-api` (no `make` here). With the database stopped, the tests that need it error, as before.
- **Stopped at:** branch `m3-connect`, not committed. Next step: PM review.
- **For the PM, choices to review:**
  - Eval runs are read from `evals/reports/*.json`. The Docker image has no `evals/`, so there it lists no runs and offers example questions only from `EXAMPLE_QUESTIONS`.
  - Saved settings apply to the web page and `cited ask`, not to eval runs.
  - An upload replaces an earlier upload of the same name, not a file ingested from the command line.
  - The origin check stops other web pages from making changes. It is not sign-in.
  - Trace days and hours are counted in the reader's time zone; the list asks for 1000 at most.
  - Sync progress is held in memory, so it assumes one API process.
- **Left:** "Open document" in the source panel still does nothing (documents are not served yet). Access groups are placeholders until M4.

## 14 Dec 2026: M2 cited answers, "I don't know", tracing and evals, worker

- **Did:** the answer pipeline (`app/answer.py`, `answerer.py`, `claude.py`, `citations.py`, `pricing.py`); migration `0003` (`traces`); `POST /ask`, `GET /passages/{chunk_id}`, `GET /traces` and `/traces/{id}` with models named after the front-end types; `cited ask` and `cited eval`; a fake answerer and judge; 56 questions in `evals/questions.yaml` (43 answerable, 13 not, 16 in the smoke set); `make eval`; a CI step for the smoke set with stand-ins; README. New dependencies: `anthropic`, `pyyaml`. M1 code changed: `search.py` (embed and retrieve split, so each is timed), `ingest.py` (takes over the CLI's folder reading as `ingest_path`), `cli.py`, `config.py`, `models.py`, `migrations/env.py`, two test files.
- **Checked:** `ruff check`, `ruff format --check` and `pytest` (149 tests) pass. `cited ask` without keys says which key is missing; with stand-ins it answers and refuses (on a throwaway database). `cited eval` with stand-ins runs, smoke and full, and all 43 expected snippets are whole in one passage.
- **Not checked:** there is no `backend/.env`, so nothing has called Claude or Voyage. The Claude requests are tested only against a mocked transport, and the full eval has not been run: accuracy, retrieval quality, citation match, refusals, cost, latency and whether prompt caching takes effect are all unknown. CI has not run. `make` is not installed on this machine, so `make eval` is untried.
- **Stopped at:** branch `m2-answers`, not committed. Database stopped. Next step: PM review, then keys and a full run.
- **For the PM, choices to review:**
  - The threshold is 0.35 and uncalibrated (the fake embedder has its own, 0.15). Pick it from the sweep table of the first real run; the README says how.
  - Claude sees passages as `c1`, `c2`, not their real ids, which are mapped back on the server.
  - A quote must be at least two words, may differ only in white space, and may not cut a word or number. Curly quotes and dashes must match exactly, so watch citation match in real runs.
  - Offsets in the API are UTF-16 units, because the front end slices JavaScript strings.
  - A refusal or cut-off reply from Claude becomes "I don't know". A failed question is traced with outcome `error`.
  - Sonnet 5.5 calls, the judge included, ask for Anthropic's server-side fallback on a refusal. Haiku 5.5 has none.
  - `GET /traces` leaves out eval questions unless asked. Traces keep a snapshot of the retrieved passages, not only their ids.
  - The eval fills its own databases (`cited_eval`, `cited_eval_fake`), so library changes cannot move the scores. It stops at 2 dollars.
  - "Citation match" counts answers where every offered quote was found; a second score counts answers that quote the expected passage.
  - The CI step downloads the 22 sample documents from GOV.UK, HSE and GitLab on every run, so a publisher being down fails the build.
  - With the stand-ins the eval never refuses, so CI does not exercise refusal in the eval (the unit tests do).
  - Prices: Claude as of 3 Nov 2026, `voyage-4` checked 14 Dec 2026.
  - For M3: no CORS yet; the channel and outcome types are wider than the front end's (`cli`, `eval`, `error`); there is no sign-in, so `/ask` must not be public.
- **Needs the owner:** `VOYAGE_API_KEY` and `ANTHROPIC_API_KEY` in `backend/.env`, then `uv run cited eval`.

## 14 Dec 2026: M1 ingest and search, worker

- **Did:** migration `0002` (`documents`, `chunks`, HNSW and GIN indexes); loaders for PDF (pypdf), Markdown and HTML; a sitemap crawler (one host, robots.txt, 1 s between requests, page cap); chunking on pages and headings then by size; `Embedder` with Voyage (REST over httpx) and a fake; hybrid search merged with RRF; the `cited` command (`ingest`, `search`, `stats`, `fetch`); sample corpus of 22 documents in `evals/corpus/` with `SOURCES.md` and `sources.toml`; README "Ingest and search".
- **Checked:** `ruff check`, `ruff format --check` and `pytest` (59 tests, against Docker Postgres) pass. Ingest and search run over the fixtures and the corpus with the fake embedder. Three live GitLab help pages crawled, then skipped as unchanged on the second run. The API image builds and `/health` is ok. Database stopped, dev tables left empty (schema at `0002`).
- **Not checked:** anything with a real Voyage key, so retrieval quality is unknown and the M1 exit check is open. CI has not run these changes.
- **Stopped at:** branch `m1-ingest`, not committed. Next step: PM review.
- **For the PM, choices to review:**
  - **Corpus differs from D10.** The GitLab handbook is out: its site says "All Rights Reserved" and the repository's licence covers "the GitLab Software". GOV.UK guidance (OGL v3.0) stands in for the handbook; GitLab docs (CC BY-SA 4.0) are the help centre; three HSE leaflets are the PDFs.
  - **After PM review (D10): no third-party files in the repo.** `evals/corpus/files/` is gitignored. `sources.toml` pins each saved file by sha256; `cited fetch` skips matching files, refuses and names mismatches with a non-zero exit, and `--accept-changes` saves them and rewrites the hashes. A clean copy fetched all 22 and matched. Tests in `tests/test_corpus.py` use a local fixture and no network. Two limits: files already present are not re-checked upstream (delete `files/` to do that), and a change to how pages are reduced also changes their hashes.
  - Defaults: `voyage-4` at 1024 dimensions; passages of about 400 tokens (500 at most, 50 overlap, estimated at four characters a token); 20 candidates from each search, 5 results, RRF k 60.
  - The title and heading go in with each passage when it is embedded. The stored text is untouched.
  - Full-text search matches any word of the question, not all of them.
  - If a document that was ready fails to re-read, its last good passages stay searchable and it shows as failed.
  - A local file is identified by its absolute path. M3 must show the file name only, not that path.
  - PDF text is tidied (wrapped lines joined, running headers removed, bullets written as "- "), so M3's highlighting on the real page needs tolerant matching. PDFs have page numbers but no headings.
  - Columns beyond the brief: `url`, `attribution`, `content` (extracted text), `index_signature`, `embedding_model`, `embedding_tokens`.
  - `pyproject.toml` now has a build system so that `cited` exists, and the `Dockerfile` installs in two steps. CI is unchanged.
  - Used `httpx` as briefed; the dev group also has `httpx2` for FastAPI's test client.
  - For M3, if anyone but the operator can enter a sitemap address, block private network addresses first.
- **Needs the owner:** `VOYAGE_API_KEY` in `backend/.env`, then `uv run cited ingest ../evals/corpus` and a few searches (about 50,000 tokens).

## 14 Dec 2026: S1 step 4, worker

- **Did:** the Settings screen at `/settings`: Answering (model, "I don't know" threshold, passages retrieved, with unsaved and saved states), Access as a preview (groups and members, what each group can see, "view as" one person) and Connections (Slack, help-centre sitemap, service keys as set or not set). New data layer calls `getAnswerSettings`, `saveAnswerSettings`, `getAccess`, `getSearchableDocuments`, `getConnections` (mock in `lib/api/mocks/settings.ts`, stubs in `http.ts`). Added `app/not-found.tsx` and `app/error.tsx`, sharing `components/shell/page-message.tsx`; deleted the now unused `coming-later.tsx`. No new dependencies. `lint`, `typecheck` and `build` pass.
- **Fixed in the final pass:** every time is now seconds to two places (the trace stages were in ms, question times had one place); "Retrieved chunks" on a trace is now "Retrieved passages"; the sample data line sits under the introduction on every screen; the skip link works after moving between pages (hidden pages kept a second `#content`); scrolled or focused items no longer hide behind the sticky header.
- **Checked in the browser:** all five screens at 1280 px and 390 px, light and dark; no sideways scroll at 390 px; the nav fits; one `h1` per page and headings in order; Settings controls by keyboard, saving, "view as", a help-centre sync showing up in Access and Connections; the not-found and error pages (error page with a planted error, "Try again" pressed, then removed). No console errors from the app apart from that planted error and the expected 404. Screenshots: `s1-step4-*.jpg` in the shared notes folder.
- **Left:** PM review.
- **Stopped at:** branch `s1-settings`, not committed. Next step: PM review.
- **For the PM, choices to review:**
  - The threshold is shown as 0 to 1 (sample default 0.35). The real score scale is for M2 to decide. Sample default for passages retrieved is 5, matching the top 5 the Evaluation screen talks about.
  - Saving changes nothing else in the preview, and the screen says so.
  - Access is read only. A document no group has been given, such as a new upload, is visible to nobody ("No group yet"). M4 should confirm that default.
  - Groups, people and access rules are invented. The sample keys show Anthropic and Voyage as set and the two Slack tokens as not set, although no real keys exist yet.
  - No "Connect Slack" button, because nothing could happen; the card says connecting is not available yet.
  - "View as" asks the data layer which documents a person can search, so the real filter stays in the database query.

## 14 Dec 2026: S1 step 3, worker

- **Did:** the Evaluation screen at `/evaluation` (run history that doubles as the run picker, six score cards with the change since the previous run, per-question table or list with a failures filter, type filter and search, and a detail panel with expected and actual answer, retrieved passages and the judge's reason) and the Traces screen at `/traces` (period picker, p50, p95, average and total cost, question count, SVG latency chart with a table view, question list with channel and outcome filters, and a detail panel with a stage waterfall and retrieved chunk ids). New data layer calls `listEvalRuns`, `getEvalRun`, `getEvalQuestion`, `getTraceSummary`, `listTraces`, `getTrace` (mocks in `lib/api/mocks/evals.ts`, `traces.ts` and `models.ts`, stubs in `http.ts`). No new dependencies. `lint`, `typecheck` and `build` pass.
- **Checked in the browser:** 1280 px and 390 px, light and dark: both screens, both detail panels (Escape closes them and focus returns) and the filters; no sideways scroll at 390 px; no console errors while the server ran. Run picker, search, empty result, trace periods, "Show 25 more" and the chart's hover, arrow keys and table view work. Ask and the Documents search still work. Chart colours pass the contrast and ordering check in both themes. Screenshots: `s1-step3-*.jpg` in the shared notes folder.
- **Left:** PM review.
- **Stopped at:** branch `s1-evaluation`, not committed. Next step: PM review.
- **For the PM, choices to review:**
  - All sample costs now come from token counts and one price table (`mocks/models.ts`: `claude-haiku-5-5` $0.10 in and $0.50 out, `claude-sonnet-5-5` $2 and $10, `voyage-4` $0.06, per million tokens). Ask's sample costs fell about tenfold and show five decimals. Check these prices before they appear anywhere as fact.
  - The judge is assumed to cost $0.005 per answered question in a run's cost.
  - Added beyond the brief: the run history has a "what changed" note for each run, and both the chart and the history can be read as tables.
  - Answer accuracy counts answerable questions only; citation match counts answers that were given. "Refused correctly" shows "n/a" for an answerable question that was answered.
  - Sample "today" is fixed at 14 Dec 2026 and the default period is 7 days. 27 Nov is a slow day, so the 30-day chart has something to show.
  - When the panel is open or the space is narrow, the tables drop columns before they turn into lists.
  - New shared pieces: `components/shell/stats.tsx`, `segmented.tsx`, tokens `--chart-second` and `--container-board`. `plain` moved to `components/documents/format.ts`.

## 14 Dec 2026: S1 step 2, worker

- **Did:** the Documents screen at `/documents`: library (table, or a list when narrow) with search, kind filter and sort, empty and no-match states, drag-and-drop and button upload with per-file progress, retry and dismiss, help-centre source with "Sync now", and a detail panel with metadata and first passages. New data layer calls `listDocuments`, `getFirstChunks`, `uploadDocuments`, `getSource`, `syncSource` (mocks in `lib/api/mocks/library.ts`, stubs in `http.ts`). `devIndicators: false`. `lint`, `typecheck` and `build` pass.
- **Checked in the browser:** 1280 px and 390 px, light and dark: upload with progress and failures, retry, sync adding a page that goes from processing to ready, detail panel (Escape closes it and focus returns), sort, filter, search, the empty library (emptied by a temporary line, since removed), no sideways scroll, no console errors while the server ran. The Ask source panel still opens, highlights and returns focus. Files were sent with scripted drop and change events, not the system file chooser. Screenshots: `s1-step2-*.jpg` in the shared notes folder.
- **Left:** PM review.
- **Stopped at:** branch `s1-documents`, not committed. Next step: PM review.
- **For the PM, choices to review:**
  - The dialog shell of the source panel moved to `components/shell/side-panel.tsx`, so both panels share it.
  - The column the step calls "chunks" is labelled "Passages", the word the Ask screen already uses.
  - A fourth kind, `html`, for uploaded HTML files; "help page" stays for pages from the sitemap.
  - In the mock, a PDF with "scan" in its name fails as a scanned PDF, and retrying it fails again. The screen says so under the drop zone. A file of another type is refused with no retry.
  - A file that fails to upload is listed under Uploads only, not added to the library. The one failed row in the library is a help page that returned "page not found".
  - The library has 11 invented documents. Ask now lists the 10 that are ready, so both screens agree.
  - Default sort is newest sync first, so new uploads appear at the top.
  - When the panel is open or the space is narrow, the table drops Kind, Length and Passages before it turns into a list.
  - New tokens: `--danger` (failures only) and `--container-library`.
  - No "Open document" button in the detail panel; the one on the source panel still does nothing.

## 14 Dec 2026: S1 step 1, worker

- **Did:** design tokens and light/dark theme (`app/globals.css`), top bar with theme toggle, data layer `lib/api` with mocks behind `NEXT_PUBLIC_USE_MOCKS=1`, Ask screen, source panel, "I don't know" state, four placeholder pages, favicon, `typecheck` script, `.claude/launch.json`. Added `radix-ui` and `lucide-react`. `lint`, `typecheck` and `build` pass, all mock quotes match their source text, and theme colours meet WCAG AA (calculated).
- **Checked in the browser:** the two-document answer with its source panel and the "I don't know" result, light and dark, at 1280 px and 390 px. Escape closes the panel and focus returns to where it was opened; Enter asks; the theme choice survives a reload; no sideways scroll at 390 px; no console errors. Screenshots are in the shared notes folder (`s1-step1-*.jpg`).
- **Left:** PM review and the owner's approval of the look.
- **Stopped at:** branch `s1-screens`, not committed. Next step: PM review.
- **For the PM, choices to review:**
  - The source panel docks beside the answer from 1024 px wide and is a bottom sheet below that.
  - Serif (Newsreader) for words from the documents, IBM Plex Sans for the interface, IBM Plex Mono for file, page, cost and time. Ink blue accent. Highlighter only for evidence; near misses get grey.
  - The brief gives no product name, so the bar says "Cited Docs". The invented company is "Corvale Freight".
  - Added beyond the brief: a Sources list under each answer, the list of documents and a "Sample data" line on the empty screen, and `getAskOverview()` in the data layer.
  - `frontend/.gitignore` now has `!.env.development`; without it the file could not be committed.
  - `next build` does not read `.env.development`, so a production build has no mock data and says the service is not connected.
  - A typed question outside the six examples gets "I don't know", saying the preview only has prepared answers.
  - "Open document" does nothing yet.
  - The auto-mode classifier refused one combined shell command (pages, favicon, script, launch file). The owner approved those files and they were then made one at a time with the editor.
  - The preview tool reads `.claude/launch.json` from the folder a session was first opened in, even after moving into the repo. For this check `npm run dev` ran in the Terminal panel (the owner's choice) and was stopped afterwards.
  - The round "N" badge in the corner is the Next.js development indicator; it covers a little text at 390 px. `devIndicators: false` in `next.config.ts` would hide it.

## 14 Dec 2026: M0 project skeleton, worker

- **Did:** built the skeleton: FastAPI `/health`, Alembic migration for pgvector, docker compose, Next.js placeholder, CI and the README "Run locally" section. Local checks passed and CI is green on pull request 1.
- **Left:** PM review and merge of pull request 1.
- **Stopped at:** branch `m0-setup`, last code commit `4ce7bdd`, next step: PM verifies `/health` and `npm run dev`, then merges.
- **For the PM:** no worktree existed for this task, so the owner approved working on `m0-setup` in the repo folder, which is still on that branch. The PM session made commit `4ce7bdd` and opened the pull request. Choices to review (database port 5433, the `typecheck` script) and two doc notes are in the pull request description.

## 14 Dec 2026: project set-up, PM

- **Did:** wrote `CLAUDE.md` brief and the records in `docs/`; created the public repo.
- **Left:** everything from M0 on.
- **Stopped at:** branch `main`, next step: M0 worker once the owner's set-up is done.
- **For the PM:** none.
