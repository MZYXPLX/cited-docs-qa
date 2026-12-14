# Cited Docs

Cited Docs answers questions about a team's own documents and quotes the exact passage behind every claim. When the documents do not cover a question, it says "I don't know" and shows the closest passages instead of guessing.

<!-- Live demo: add the line with its address here once it is deployed. -->

What it shows:

- Retrieval-augmented generation on Postgres with pgvector, searching by meaning and by words
- Citations checked word for word by the server, and "I don't know" as a designed answer
- A fixed evaluation set covering retrieval, accuracy, citations and refusals
- Cost and time traced for every question, stage by stage
- Access by group, filtered inside the SQL of both searches
- The same answers on a web page and in Slack

Built with Python 3.12, FastAPI, Postgres 16, Claude, Voyage AI embeddings, Next.js and TypeScript.

## How a question is answered

```mermaid
flowchart TD
    Q["Question, from the web page, Slack or the command line"] --> E["Embed the question"]
    E --> V
    E --> F
    subgraph DB["Postgres: both searches read only the asker's documents"]
        V["Vector search (pgvector)"]
        F["Full-text search"]
    end
    V --> R["Merge with reciprocal rank fusion"]
    F --> R
    R --> T{"Closest passage<br/>similar enough?"}
    T -- yes --> C["Claude returns sentences,<br/>each with its quotes"]
    C --> K{"Quotes word for word<br/>in their passages?"}
    K -- yes --> A["Answer with numbered citations"]
    T -- no --> U["I don't know,<br/>with the closest passages"]
    C -- "not covered" --> U
    K -- "no sentence left" --> U
    A --> X["Trace: tokens, cost, time per stage"]
    U --> X
```

Why it is built this way:

- **Two searches, merged by rank.** Embeddings find the same idea in other words; full-text search catches exact terms, such as a form number. Reciprocal rank fusion merges the two by position, so their scores never need a shared scale.
- **A threshold before the model call.** If even the closest passage is far from the question, Claude is not asked. That costs nothing and gives the model no chance to answer from memory.
- **A quote check after it.** A quote that is not in its passage is thrown away (only white space may differ), and so is a sentence with none left. This proves the words are in the document, not that the sentence follows from them; the accuracy score in the evals checks that.
- **Access in SQL.** Hidden passages are never fetched, so they cannot take places in the results or reach the prompt. There is no sign-in: the people are demo personas picked from a menu.
- **Stand-ins for the paid services.** CI tests the whole path with no keys and no spend.
- **A pinned corpus.** The repository holds the sample documents' addresses and sha256 hashes, not the files, which belong to their publishers. A changed page is reported instead of quietly moving the scores.

## Evals and cost

[evals/questions.yaml](evals/questions.yaml) holds 43 questions that the sample documents answer and 13 near misses that they do not. A run measures retrieval (recall@5 and MRR), answer accuracy (judged by Claude Sonnet 5.5), whether every quote is word for word, whether the expected passage is the one quoted, refusal precision and recall, and the cost and time of each question.

<!-- eval results: start -->

No full run of the question set with real models has been recorded yet, so there are no scores to show.

<!-- eval results: end -->

With both keys set (below), these record a run from `backend/` and write its numbers into the block above, never typed by hand. A run stops once it has spent 2 dollars. Each report also shows what every value of the threshold would have done, so it can be read off a table ([how](docs/architecture.md#choosing-the-threshold)).

```sh
uv run cited fetch
uv run cited eval
uv run cited eval --update-readme
```

## Run it yourself

You need Git, Docker, [uv](https://docs.astral.sh/uv/) and Node 24. The commands work in PowerShell and in a Unix shell.

### Without keys

Stand-ins take the place of the embedding model and Claude. They only match words and copy sentences, so you can try every screen but the answers say nothing about quality.

1. Get the code and start the database (Postgres with pgvector, on port 5433):

```sh
git clone https://github.com/MZYXPLX/cited-docs-qa.git
cd cited-docs-qa
docker compose up -d --wait db
```

2. Make a file called `backend/.env` with these lines:

```sh
DATABASE_URL=postgresql+psycopg://cited:cited@localhost:5433/cited
EMBEDDER=fake
ANSWERER=fake
```

3. Load the sample documents (about 2 MB, downloaded from their publishers), ask a question and start the API:

```sh
cd backend
uv sync
uv run alembic upgrade head
uv run cited seed-demo
uv run cited ask "What break do I get if I work more than 6 hours a day?"
uv run uvicorn app.main:app
```

4. In a second terminal, from the repository root, make a file called `frontend/.env.development.local` with the line `NEXT_PUBLIC_USE_MOCKS=0`, then start the web page:

```sh
cd frontend
npm ci
npm run dev
```

Open <http://localhost:3000>. (Without that file the page shows invented sample data and needs no back end.)

### With keys

You need a [Voyage AI](https://dash.voyageai.com) key for embeddings and an [Anthropic](https://console.anthropic.com) key for answers. Every question then costs money on them.

Follow the same steps, but in `backend/.env` put `VOYAGE_API_KEY=...` and `ANTHROPIC_API_KEY=...` in place of the `EMBEDDER` and `ANSWERER` lines. If you have already loaded the documents with the stand-ins, stop the API and, from `backend/`, index them again with real embeddings:

```sh
uv run cited seed-demo
uv run uvicorn app.main:app
```

### Checks

Each block starts from the repository root. The tests need the database running; they make and drop their own databases, so your documents are left alone.

```sh
cd backend
uv run ruff check
uv run ruff format --check
uv run pytest
uv run cited eval --subset smoke --fake
```

```sh
cd frontend
npm run check:api
npm run lint
npm run typecheck
npm run build
```

## Slack

The bot answers mentions and direct messages in a thread, with the same citations and the same "I don't know" as the web page. It connects out to Slack (Socket Mode), so it runs on your own machine and needs no public address.

<details>
<summary>Set-up steps</summary>

In a workspace where you may install apps:

1. At <https://api.slack.com/apps> choose **Create New App**, then **From a manifest**. Pick the workspace and paste [slack/manifest.yaml](slack/manifest.yaml). It asks for three permissions: see messages that mention the app, read direct messages sent to it, and reply.
2. Under **Install App**, install it to the workspace and copy the **Bot User OAuth Token** (it starts `xoxb-`).
3. Under **Basic Information**, **App-Level Tokens**, generate a token with the `connections:write` scope and copy it (it starts `xapp-`).
4. Add both to `backend/.env`:

```sh
SLACK_BOT_TOKEN=xoxb-...
SLACK_APP_TOKEN=xapp-...
```

Then, from `backend/`, with the database running and documents loaded:

```sh
uv run cited slack
```

It runs until you stop it with Ctrl+C. Send the app a direct message, or add it to a channel with `/invite @Cited Docs` and mention it. To try the set-up before you have the AI keys, run `uv run cited slack --fake` over documents loaded with the stand-ins.

Set `WEB_BASE_URL` (for example `http://localhost:3000`) to give each source an **Open passage** link. A Slack user linked to a demo person with `cited people --link` reads what that person may read; anyone else reads only the Everyone group. Each question spends money on your keys. Run one copy of the bot; it remembers which messages it has answered only while it runs.

</details>

## Deploying the demo

A public copy on free plans: the web page on Netlify, the API on Render and Postgres with pgvector on Supabase. The API runs in **demo mode** there: nothing can be changed, and questions are rate limited with a daily spending cap.

**There is no sign-in.** Do not put the API on the public internet unless it is in demo mode.

<details>
<summary>Demo mode and the deployment steps</summary>

The Slack bot is not hosted, since it needs a process that never sleeps.

### What demo mode does

`DEMO_MODE=true` (off unless set; `render.yaml` sets it):

- Uploads, syncs, group changes and settings changes are refused (403), whoever the page asks as.
- A question is refused (429) when it is over 400 characters, when a visitor has asked 10 in 10 minutes, when all visitors together have asked 60 in 10 minutes, or once the day (UTC) has cost 1 dollar in traces. The browser chooses its visitor id and could send a new one, which is why there is also a limit for all visitors and a daily cap.
- A visitor sees only the traces of their own questions, and the administrator sees no more. Traces older than 30 days are deleted when the API starts and every six hours while it runs.
- Answers use the one model in the settings.

The limits are `DEMO_QUESTION_MAX_CHARS`, `DEMO_VISITOR_QUESTIONS`, `DEMO_TOTAL_QUESTIONS`, `DEMO_RATE_WINDOW_SECONDS`, `DEMO_DAILY_SPEND_USD` and `DEMO_TRACE_DAYS`. The rate limit is held in memory, so a restart resets it.

### 1. Keys and accounts

The code must be on `main` in your GitHub repository. Sign up for [Supabase](https://supabase.com), [Render](https://render.com) and [Netlify](https://www.netlify.com) (signing in with GitHub is simplest), and get an [Anthropic API key](https://console.anthropic.com) and a [Voyage AI key](https://dash.voyageai.com). Set a monthly spend limit on the Anthropic account as well: the demo's daily cap is its own count, not the bill.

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

1. **New**, **Blueprint**, and choose the repository. Render reads `render.yaml`, which names the service `cited-docs-qa-api`.
2. It asks for the values that are not in the file:

| Variable | Value |
|---|---|
| `DATABASE_URL` | The session pooler string from step 2 |
| `ANTHROPIC_API_KEY` | Your Anthropic key |
| `VOYAGE_API_KEY` | Your Voyage key |
| `CORS_ORIGINS` | `https://cited-docs-qa.netlify.app`, where step 5 puts the web page |

3. Apply, and wait for the build. The container brings the tables up to date, then starts.
4. Open `https://cited-docs-qa-api.onrender.com/health` (it should say `ok`) and `/about` (it should say `"demoMode": true`). If Render gave the service another address, put that one in `netlify.toml` before step 5.

Later pushes to `main` deploy once CI has passed.

### 5. Web page on Netlify

1. In your Netlify team's dashboard, choose **Add new project**, then **Import a Git repository**, and pick the repository.
2. Netlify reads `netlify.toml`, which sets the folder (`frontend`), the build command, the Node version and, for production, `NEXT_PUBLIC_API_URL`. There is nothing to add by hand; leave `NEXT_PUBLIC_USE_MOCKS` unset.
3. Set the project name to `cited-docs-qa`, so that the address is `https://cited-docs-qa.netlify.app`, then deploy.
4. If the name could only be changed after the first deploy, deploy once more: the share image's link takes the site's address at build time.

### 6. Let the page talk to the API

In Render, open the service, **Environment**, and check that `CORS_ORIGINS` is exactly `https://cited-docs-qa.netlify.app` (or the address Netlify gave, if that name was taken): no path and no `/` at the end (several are separated by commas). If you change it, save and deploy. Netlify's deploy previews have other addresses, so they are not connected to the API.

### Good to know

- Render stops a free service after 15 minutes without requests, so the next visitor waits about a minute.
- Supabase pauses a free project that is left unused; restore it from its dashboard.
- The Evaluation screen shows the reports in `evals/reports/` as they were when the image was built, so commit a real run to show its scores.

</details>

## More

- [docs/architecture.md](docs/architecture.md): how each part works, every command, every setting and the API routes
- [docs/DECISIONS.md](docs/DECISIONS.md) and [docs/MILESTONES.md](docs/MILESTONES.md): what was decided, and the plan
- [evals/corpus/SOURCES.md](evals/corpus/SOURCES.md): the sample documents, their licences and credit lines
