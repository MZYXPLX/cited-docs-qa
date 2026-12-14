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

You need Docker, [uv](https://docs.astral.sh/uv/) and Node 24. No API keys are needed yet.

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

Checks, also from `backend/` (the tests need the database running):

```sh
uv run ruff check
uv run ruff format --check
uv run pytest
```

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
