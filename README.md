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
