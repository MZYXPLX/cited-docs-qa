# cited-docs-qa

Ask questions about your team's documents and get answers that quote the exact passage they came from, or a plain "I don't know" when the documents don't cover it. Works on a web page and in Slack.

Status: in development. See [docs/MILESTONES.md](docs/MILESTONES.md) for the plan.

## What it shows

- Retrieval-augmented generation on Postgres + pgvector, with hybrid (vector + full-text) search
- Answers where every claim is backed by a verbatim, checked citation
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

The crawler stays on the sitemap's host, obeys `robots.txt`, waits a second between requests and stops at the page limit. Running ingest again skips documents that have not changed, and indexes them again if the embedding model or the chunk sizes have.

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

How a question is answered:

1. Hybrid search finds the passages. If even the closest is under the threshold, the reply is "I don't know" and Claude is not asked.
2. Otherwise Claude reads the top five passages and returns sentences, each with the quotes that support it. Claude Haiku 5.5 answers by default; Sonnet 5.5 can be chosen for one question.
3. Every quote is looked for in its passage, word for word (only white space may differ). A sentence with no quote left is dropped, and if no sentence is left the reply is "I don't know".
4. A trace records the tokens, cost and time of each stage: embed, retrieve, generate and check.

Model names and prices are in `backend/app/config.py`.

### API

With the API running, its routes are listed at <http://localhost:8000/docs>.

| Request | Returns |
|---|---|
| `POST /ask` with `{"question": "..."}`, and optionally `"model"` | An answer with citations, or "I don't know" with the closest passages. `status` says which. |
| `GET /passages/{chunk_id}` | A cited passage with the text before and after it |
| `GET /traces` and `GET /traces/{id}` | What each question cost and how long each stage took |

There is no sign-in yet, so keep the API on your own machine: anyone who can reach `/ask` spends money on your keys.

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

Then open <http://localhost:3000>. Checks, also from `frontend/`:

```sh
npm run lint
npm run typecheck
npm run build
```
