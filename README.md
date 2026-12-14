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

You need Docker, [uv](https://docs.astral.sh/uv/) and Node 24. You can ingest and search without any API key; a Voyage AI key turns on real embeddings.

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

Model names, the vector size, chunk sizes and search settings are read from the environment; the names are in `backend/.env.example` and the defaults in `backend/app/config.py`. The vector size is fixed when the table is created: after changing `EMBEDDING_DIM`, run `uv run alembic downgrade 0001`, then `uv run alembic upgrade head`, and ingest again.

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
