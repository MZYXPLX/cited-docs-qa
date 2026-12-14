# cited-docs-qa

Ask questions about your team's documents and get answers that quote the exact passage they came from, or a plain "I don't know" when the documents don't cover it. Works on a web page and in Slack.

Status: in development. See [docs/MILESTONES.md](docs/MILESTONES.md) for the plan.

## What it shows

- Retrieval-augmented generation on Postgres + pgvector, with hybrid (vector + full-text) search
- Answers where every claim is backed by a verbatim, checked citation
- Access by group, filtered inside both search queries, so a hidden document is never retrieved
- A library kept current: changed sources are indexed again and removed ones taken out
- A fixed evaluation set with retrieval and accuracy scores
- Cost and latency tracing for every question
- A Slack bot and a web interface built in Next.js

## Stack

Python 3.12, FastAPI, Postgres 16 + pgvector, Claude, Voyage AI embeddings, Next.js, TypeScript, Tailwind.

## Run locally

You need Docker, [uv](https://docs.astral.sh/uv/) and Node 24. You can try everything without an API key, using stand-ins that only match words. Real search needs a Voyage AI key, and real answers need an Anthropic key as well.

### API and database in Docker

```sh
docker compose up --build
```

This starts Postgres with pgvector, applies the migrations and serves the API. Check it at <http://localhost:8000/health>.

The database is published on `localhost:5433`, so that it does not clash with a Postgres already on 5432. Set `DB_PORT` to use another port.

### Back end on your machine

Copy `backend/.env.example` to `backend/.env` and set `DATABASE_URL` to the local database from `docker-compose.yml`:

```sh
DATABASE_URL=postgresql+psycopg://cited:cited@localhost:5433/cited
```

Then:

```sh
docker compose up -d db
cd backend
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --reload
```

Checks, also from `backend/`. The tests need the database running; they create and drop their own `cited_test` databases, so your documents are left alone.

```sh
uv run ruff check
uv run ruff format --check
uv run pytest
```

### Ingest and search

From `backend/`, with the database running and migrated. To try it straight away, use the fake embedder, which needs no key:

```sh
uv run cited --embedder fake ingest tests/fixtures/library
uv run cited --embedder fake search "how many holiday days can I carry over" -k 3
```

The fake embedder only matches words. For real search, add `VOYAGE_API_KEY=...` to `backend/.env` and leave out `--embedder fake`. Then fetch and ingest the sample corpus:

```sh
uv run cited fetch                     # 22 freely licensed documents, about 2 MB
uv run cited ingest ../evals/corpus
uv run cited search "how long can a lorry driver drive in a day" -k 5
uv run cited stats
```

The sample documents belong to their publishers and are not in this repository. `cited fetch` downloads them and checks each against a recorded sha256; if a publisher has changed one since, it says which and exits with an error, and `--accept-changes` takes the new version. Their addresses, licences and credit lines are in [evals/corpus/SOURCES.md](evals/corpus/SOURCES.md).

`cited ingest` takes a file (PDF, Markdown or HTML), a folder, or the address of a help centre's sitemap:

```sh
uv run cited ingest path/to/handbook.pdf
uv run cited ingest https://docs.gitlab.com/sitemap.xml --prefix /user/profile/ --max-pages 20
```

The crawler stays on the sitemap's host, obeys `robots.txt`, waits a second between requests and stops at the page limit.

Running ingest again on the same folder or sitemap keeps the library current:

- a document whose text is unchanged is skipped (its content hash matches), unless the embedding model or the chunk sizes have changed;
- a changed one is chunked and embedded again, and its "Text changed" time moves on;
- one that is no longer in the folder or the sitemap is removed, with its passages. A citation of a removed passage then says the passage no longer exists. A sitemap that could not be read in full removes nothing, and pages past `--max-pages` are kept as they are. A file ingested on its own is never removed this way.

New documents can be read by everyone (the "Everyone" group). To give them other groups, name each with `--group`; ingesting again without `--group` keeps the groups a document already has:

```sh
uv run cited ingest path/to/salary-bands.pdf --group managers --group people
```

Search combines nearest vectors with Postgres full-text search, merged by reciprocal rank fusion. Each result shows the document, the page or heading, the passage exactly as extracted, and its rank in both searches.

Model names, the vector size, chunk sizes and search settings are read from the environment; the names are in `backend/.env.example` and the defaults in `backend/app/config.py`. The vector size is fixed when the table is created: after changing `EMBEDDING_DIM`, run `uv run alembic downgrade 0001` (this removes the documents and the traces), then `uv run alembic upgrade head`, and ingest again.

### Ask

From `backend/`. Real answers need both keys in `backend/.env`:

```sh
VOYAGE_API_KEY=...
ANTHROPIC_API_KEY=...
```

```sh
uv run cited ask "how much notice should I give before taking annual leave?"
uv run cited ask "who pays for glasses needed for screen work?" --model claude-sonnet-5-5
```

To see the whole path without keys, ingest with the fake embedder and add `--fake`:

```sh
uv run cited --embedder fake ingest ../evals/corpus
uv run cited ask "what break do I get if I work more than 6 hours a day?" --fake
```

The stand-ins only match words and reply with sentences copied from the passages, so they show how the pipeline behaves and nothing about quality. Ingesting with the fake embedder indexes those documents again, so ingest them once more without it to go back to real search.

`cited ask` and `cited search` read every document, as the eval does. To ask as one of the demo people instead, add `--as`, for example `--as sam`.

How a question is answered:

1. Hybrid search finds the passages. If even the closest is under the threshold, the reply is "I don't know" and Claude is not asked.
2. Otherwise Claude reads the top five passages and returns sentences, each with the quotes that support it. Claude Haiku 5.5 answers by default; Sonnet 5.5 can be chosen for one question.
3. Every quote is looked for in its passage, word for word (only white space may differ). A sentence with no quote left is dropped, and if no sentence is left the reply is "I don't know".
4. A trace records the tokens, cost and time of each stage: embed, retrieve, generate and check.

Model names and prices are in `backend/app/config.py`.

### Access by group

A person can read a document only if they share a group with it. The migrations add five groups (Everyone, Drivers, Depot managers, People team, IT) and five demo people at Corvale Freight, the invented company of the sample data:

| Person | Groups |
|---|---|
| Sam Okafor | Everyone, Drivers |
| Elena Marsh | Everyone, Drivers, Depot managers |
| Ruth Kamara | Everyone, People team |
| Tom Whitaker | Everyone |
| Mei Foster | Every group; the administrator |

New documents join Everyone unless given other groups. A document with no group can be read by no one. The filter is part of both search queries (vector and full text), so a hidden passage never takes a place in the top results, and it also guards passages, the library, traces and the passages offered with "I don't know". Only the administrator may change a document's groups or the answer settings.

These people are a demo, not accounts. The web page has a **Demo user** menu in its header; each request names the chosen person in an `X-Demo-Person` header, and a request without one asks as Sam (`DEMO_PERSON`). Anyone can pick any person, so this shows how access works but protects nothing: real sign-in is not part of this project. The eval and the command line read every document as a service person (`SERVICE_PERSON`) that the switcher does not offer.

To list the people, or to link a Slack user to one of them (the Slack user id is in their Slack profile, under **Copy member ID**):

```sh
uv run cited people
uv run cited people --link elena U012ABCDEF
```

### Slack

The bot answers when someone mentions it in a channel or sends it a direct message, always in a thread. It gives the same cited answers and the same "I don't know" as the web page, uses the saved settings, and every question is traced. It connects out to Slack (Socket Mode), so it runs on your machine and needs no public address.

Set it up once, in a workspace where you may install apps:

1. At <https://api.slack.com/apps> choose **Create New App**, then **From a manifest**. Pick the workspace and paste [slack/manifest.yaml](slack/manifest.yaml). It asks for three permissions: see messages that mention the app, read direct messages sent to it, and reply.
2. Under **Install App**, install it to the workspace and copy the **Bot User OAuth Token** (it starts `xoxb-`).
3. Under **Basic Information**, **App-Level Tokens**, generate a token with the `connections:write` scope and copy it (it starts `xapp-`).
4. Add both to `backend/.env`:

```sh
SLACK_BOT_TOKEN=xoxb-...
SLACK_APP_TOKEN=xapp-...
```

Then, from `backend/`, with the database running, migrated and holding some documents:

```sh
uv run cited slack
```

It runs until you stop it with Ctrl+C. Send the app a direct message, or add it to a channel with `/invite @Cited Docs` and mention it. To try the Slack set-up before you have the AI keys, ingest with `--embedder fake` and run `uv run cited slack --fake`.

Set `WEB_BASE_URL` (for example `http://localhost:3000`) to give each source an **Open passage** link to `<address>/?passage=<id>`, which opens the passage on the Ask screen.

A Slack user linked to a demo person with `cited people --link` reads what that person may read; anyone else reads only the Everyone group. Each question spends money on your keys. Run one copy of the bot; it remembers which messages it has answered only while it runs.

### API

**There is no sign-in, so do not expose the API publicly unless it is in demo mode** (see [Deploying the demo](#deploying-the-demo)). Without it, anyone who can reach the API can name any demo person, including the administrator, and so spend money on your keys, add documents and change settings. Docker Compose publishes it on `127.0.0.1` only. In a browser, only the front end's origin may read its replies or change anything (`CORS_ORIGINS`, by default `http://localhost:3000`), which stops other web pages from using it but is not sign-in.

With the API running, its routes are listed at <http://localhost:8000/docs>. Every route answers for the person named in the `X-Demo-Person` header, or for `DEMO_PERSON` without one.

| Request | Does |
|---|---|
| `POST /ask` with `{"question": "..."}`, and optionally `"model"` | Answers with citations, or says "I don't know" with the closest passages. `status` says which. |
| `GET /passages/{chunk_id}` | A cited passage with the text before and after it. A passage the person may not read is "not found", like one that never existed. |
| `GET /overview/ask` | The organisation's name, the documents and some questions to try |
| `GET /documents`, `GET /documents/{id}/chunks` | The library, and how one document begins |
| `POST /documents` with a `file`, and optionally `groups` | Adds a PDF, Markdown or HTML file and indexes it in the background. A file with the same name replaces an earlier one the person may read, keeping its groups; otherwise it becomes a new document, so a hidden one is neither changed nor revealed. Only the administrator may give `groups`. |
| `GET /source`, `POST /source/sync`, `GET /source/sync` | The help centre: what is known of it, read it again, and how that is going |
| `GET /eval/runs`, `/eval/runs/{run}`, `/eval/runs/{run}/questions/{question}` | The reports in `evals/reports/` |
| `GET /traces`, `/traces/summary`, `/traces/{id}` | What each question cost and how long each stage took: the person's own questions, or everyone's for the administrator |
| `GET /settings`, `PUT /settings` | The answer model, the "I don't know" threshold and how many passages the model reads. Only the administrator may change them. |
| `GET /connections` | Which service keys are set, never their values, and whether Slack has both its tokens |
| `GET /people` | The demo people and their groups |
| `GET /access`, `PUT /access/documents/{id}` | Groups, people and each document's groups; the administrator changes them |
| `GET /access/people/{id}/documents` | The documents a person's search can return: your own, or anyone's for the administrator |
| `GET /about` | Whether this copy is a public demo, whether anything can be changed, and where the code is |

Demo mode changes some of this: `POST /ask` may refuse a question (429), every other change is refused (403), and the trace routes show only the questions sent with the same `X-Visitor-Id`.

Saved settings are used by the web page and by `cited ask`. They win over `ANSWER_MODEL`, `ANSWER_THRESHOLD` and `SEARCH_TOP_K`, except that a threshold saved while another embedding model was in use is ignored. Eval runs use the environment, not the saved settings.

To show your own organisation and questions, set `ORGANISATION` and `EXAMPLE_QUESTIONS` (a JSON list) in `backend/.env`. To let the Documents screen sync a help centre, set `HELP_CENTRE_SITEMAP_URL` and, to keep only part of it, `HELP_CENTRE_PREFIX`. To sync it on a schedule as well, set `HELP_CENTRE_SYNC_MINUTES` (0, the default, means only when asked): the API then syncs it in the background every so many minutes while it runs, skipping a turn when a sync is already under way.

### Evaluate

[evals/questions.yaml](evals/questions.yaml) holds 56 fixed questions over the sample corpus: 43 that it answers and 13 close to it that it does not. From `backend/`, after `uv run cited fetch`:

```sh
uv run cited eval                          # the full set, with real models
uv run cited eval --subset smoke --fake    # 16 questions with stand-ins, no keys
```

`make eval` does the same as the first from the repository root, and `make eval ARGS="--subset smoke --fake"` as the second.

A run uses its own database (`cited_eval`, or `cited_eval_fake`), made next to yours and filled with the corpus. It writes a JSON and a Markdown report to `evals/reports/` with retrieval recall@5 and MRR, answer accuracy (judged by Claude Sonnet 5.5), citation match, refusal precision and recall, cost and latency. It stops once it has spent 2 dollars (`EVAL_MAX_COST_USD`). Stand-in reports are not kept in git; CI runs the smoke set with the stand-ins to show that the harness works.

No run with real models has been made yet, so there are no scores to show here.

### Choosing the "I don't know" threshold

The threshold is the similarity, from 0 to 1, that the closest passage must reach before Claude is asked. It is 0.35 (`ANSWER_THRESHOLD`), a starting value not yet set from a real run. To set it:

1. Run `uv run cited eval`.
2. Read the "Threshold" table in the Markdown report. For each value it shows how many answerable questions would get through and how many unanswerable ones would be stopped. One run is enough for the whole table.
3. Take the highest value that still lets every answerable question through. Claude can still say "I don't know" to what gets through, so err low.
4. Set `ANSWER_THRESHOLD` in `backend/.env` and check it with another run.

`--threshold 0.4` tries a value for one run. Set the threshold again after changing the embedding model, because each model scores differently.

### Front end

```sh
cd frontend
npm ci
npm run dev
```

Then open <http://localhost:3000>. Out of the box `npm run dev` shows invented sample data and needs no back end (`NEXT_PUBLIC_USE_MOCKS=1` in `frontend/.env.development`).

To use your own API instead, make `frontend/.env.development.local`, which is not kept in git:

```sh
NEXT_PUBLIC_USE_MOCKS=0
NEXT_PUBLIC_API_URL=http://localhost:8000
```

Start the API (above), then start `npm run dev` again. To see it all work without keys, put `EMBEDDER=fake` and `ANSWERER=fake` in `backend/.env` before you start the API, and ingest some documents. A production build (`npm run build`) uses the API unless `NEXT_PUBLIC_USE_MOCKS=1` is set when it is built.

The screens read everything through `frontend/lib/api`. Its types in `types.ts` are generated from the API's OpenAPI schema, never written by hand: after changing `backend/app/schemas.py`, run `npm run gen:api` here (or `make gen-api` from the root). CI fails if they are out of date.

Checks, also from `frontend/`:

```sh
npm run check:api
npm run lint
npm run typecheck
npm run build
```

## Deploying the demo

A public copy on free plans: the web page on Vercel, the API on Render (from `render.yaml`) and Postgres with pgvector on Supabase. The API runs in **demo mode** there. The Slack bot is not hosted, since it needs a process that never sleeps.

### What demo mode does

`DEMO_MODE=true` (off unless set; `render.yaml` sets it):

- Uploads, syncs, group changes and settings changes are refused (403), whoever the page asks as.
- A question is refused (429) when it is over 400 characters, when a visitor has asked 10 in 10 minutes, when all visitors together have asked 60 in 10 minutes, or once the day (UTC) has cost 1 dollar in traces. The browser chooses its visitor id and could send a new one, which is why there is also a limit for all visitors and a daily cap.
- A visitor sees only the traces of their own questions, and the administrator sees no more. Traces older than 30 days are deleted when the API starts and every six hours while it runs.
- Answers use the one model in the settings.

The limits are `DEMO_QUESTION_MAX_CHARS`, `DEMO_VISITOR_QUESTIONS`, `DEMO_TOTAL_QUESTIONS`, `DEMO_RATE_WINDOW_SECONDS`, `DEMO_DAILY_SPEND_USD` and `DEMO_TRACE_DAYS`. The rate limit is held in memory, so a restart resets it.

### 1. Keys and accounts

The code must be on `main` in your GitHub repository. Sign up for [Supabase](https://supabase.com), [Render](https://render.com) and [Vercel](https://vercel.com) (signing in with GitHub is simplest), and get an [Anthropic API key](https://console.anthropic.com) and a [Voyage AI key](https://dash.voyageai.com). Set a monthly spend limit on the Anthropic account as well: the demo's daily cap is its own count, not the bill.

### 2. Database on Supabase

1. **New project.** Choose a region near Frankfurt, where `render.yaml` puts the API. Give the database a long password of letters and digits (other characters would have to be percent-encoded in the address).
2. **Database**, **Extensions**: search for `vector` and enable it.
3. **Integrations**, **Data API**: turn **Enable Data API** off. The app talks to Postgres directly, and left on, that API could expose the tables to anyone with the project's public key.
4. **Connect** (top of the page): copy the **Session pooler** string, on port 5432, and put your password in it. It looks like `postgresql://postgres.<project>:<password>@<host>.pooler.supabase.com:5432/postgres`.

Use the session pooler, not the other two. The direct connection is IPv6 only on the free plan, and Render's documentation does not say it can reach IPv6. The transaction pooler (port 6543) does not support prepared statements, which the database driver uses.

### 3. Fill the database, from your computer

Render's free plan has no shell, so this runs on your machine against Supabase. Put `VOYAGE_API_KEY` in `backend/.env`, then, in PowerShell from `backend/`:

```powershell
$env:DATABASE_URL = "postgresql://postgres.<project>:<password>@<host>.pooler.supabase.com:5432/postgres"
uv run alembic upgrade head
uv run cited seed-demo
Remove-Item Env:DATABASE_URL
```

(In bash, use `export DATABASE_URL="..."` and `unset DATABASE_URL`.) Do not run the tests while it is set.

`seed-demo` fetches the sample corpus, indexes it and lets only Drivers read the two drivers' hours pages, so that access by group can be seen: ask about drivers' hours as Sam, then as Tom. It is safe to run again, and indexes only what is new, changed or failed last time (a rate limit, say). If a publisher has edited a page since its hash was recorded, it indexes nothing and says which; `uv run cited seed-demo --accept-changes` takes the new versions, and records their hashes in `evals/corpus/sources.toml`.

### 4. API on Render

1. **New**, **Blueprint**, and choose the repository. Render reads `render.yaml`.
2. It asks for the values that are not in the file:

| Variable | Value |
|---|---|
| `DATABASE_URL` | The session pooler string from step 2 |
| `ANTHROPIC_API_KEY` | Your Anthropic key |
| `VOYAGE_API_KEY` | Your Voyage key |
| `CORS_ORIGINS` | The web page's address. Not known yet: put `http://localhost:3000` and correct it in step 6 |

3. Apply, and wait for the build. The container brings the tables up to date, then starts.
4. Open `<the service's address>/health` (it should say `ok`) and `/about` (it should say `"demoMode": true`).

Later pushes to `main` deploy once CI has passed.

### 5. Web page on Vercel

1. **Add New**, **Project**, and import the repository.
2. Set **Root Directory** to `frontend`.
3. Add the environment variable `NEXT_PUBLIC_API_URL`: the Render address, with no `/` at the end. Leave `NEXT_PUBLIC_USE_MOCKS` unset.
4. **Deploy**, and copy the site's address.

### 6. Let the page talk to the API

In Render, open the service, **Environment**, and set `CORS_ORIGINS` to the site's address exactly, such as `https://cited-docs.vercel.app`: no path and no `/` at the end (several are separated by commas). Save; Render restarts the API. Vercel's preview addresses differ from this one and are not allowed.

### Good to know

- Render stops a free service after 15 minutes without requests, so the next visitor waits about a minute.
- Supabase pauses a free project that is left unused; restore it from its dashboard.
- The Evaluation screen shows the reports in `evals/reports/` as they were when the image was built, so commit a real run to show its scores.
