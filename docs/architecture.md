# Architecture and reference

How each part works, and every command, setting and route. The short version is in the [README](../README.md).

## Layout

| Folder | Holds |
|---|---|
| `backend/` | The API, ingest, search, answering, the eval runner, the Slack bot, the `cited` command, migrations and tests |
| `frontend/` | The web page (Next.js) |
| `evals/` | The question set, the list of sample documents and the reports |
| `slack/` | The Slack app manifest |
| `docs/` | This file, the decisions, the milestones and the session log |

## Ingest

`cited ingest` and the Documents screen take PDF, Markdown and HTML. The command line also takes a folder, or the address of a help centre's sitemap. The crawler stays on the sitemap's host, obeys `robots.txt`, waits a second between requests and stops at the page limit.

Documents are cut on pages and headings first, then by size: about 400 tokens a passage, 500 at most, with 50 of overlap. Every passage is a span of the document's extracted text, so it is verbatim by construction. Passages are embedded with `voyage-4` (1024 dimensions) and stored in Postgres with pgvector.

Reading the same folder or sitemap again keeps the library current:

- a document whose text is unchanged is skipped (its content hash matches), unless the embedding model or the chunk sizes have changed;
- a changed one is cut and embedded again, and its "Text changed" time moves on;
- one that is no longer in the folder or the sitemap is removed, with its passages. A citation of a removed passage then says the passage no longer exists. A sitemap that could not be read in full removes nothing, and pages past `--max-pages` are kept as they are. A file ingested on its own is never removed this way.

The vector size is fixed when the table is created. After changing `EMBEDDING_DIM`, run `uv run alembic downgrade 0001` (this removes the documents and the traces), then `uv run alembic upgrade head`, and ingest again.

## Answering a question

1. **Embed** the question.
2. **Retrieve.** The 20 nearest passages by cosine distance (an HNSW index, scanned iteratively so that the access filter cannot leave it short) and the 20 best full-text matches for any word of the question are merged by reciprocal rank fusion (k = 60). Both queries read only the asker's documents.
3. **Threshold.** If nothing is found, or the closest passage's similarity is below the threshold, the reply is "I don't know" and Claude is not asked.
4. **Generate.** Claude reads the top five passages and returns structured output: whether they cover the question, and sentences, each with quotes that name a passage. Claude Haiku 5.5 answers by default; Sonnet 5.5 can be chosen.
5. **Check.** Each quote must be in the passage it names, word for word apart from white space, starting and ending on whole words and numbers ("9 hours" is not found inside "19 hours"), and at least two words long. A sentence with no quote left is removed; if none is left, the reply is "I don't know".
6. **Trace.** Tokens, cost and milliseconds are recorded for each of embed, retrieve, generate and check.

An "I don't know" reply says why and shows the three closest passages.

## Access by group

A person can read a document only if they share a group with it. The migrations add five groups (Everyone, Drivers, Depot managers, People team, IT) and five demo people at Corvale Freight, the invented company of the sample data:

| Person | Id | Groups |
|---|---|---|
| Sam Okafor | `sam` | Everyone, Drivers |
| Elena Marsh | `elena` | Everyone, Drivers, Depot managers |
| Ruth Kamara | `ruth` | Everyone, People team |
| Tom Whitaker | `tom` | Everyone |
| Mei Foster | `mei` | Every group; the administrator |

New documents join Everyone unless given other groups. A document with no group can be read by no one. The filter is part of both search queries, and it also guards passages, the library, traces and the passages offered with "I don't know". Only the administrator may change a document's groups or the answer settings.

**These people are a demo, not accounts.** The web page has a **Demo user** menu; each request names the chosen person in an `X-Demo-Person` header, and a request without one asks as Sam (`DEMO_PERSON`). Anyone can pick anyone, so this shows how access works but protects nothing. The eval and the command line read every document as a service person (`SERVICE_PERSON`) that the menu does not offer.

Without demo mode, anyone who can reach the API can name the administrator, and so spend money on your keys, add documents and change settings. Docker Compose publishes it on `127.0.0.1` only. In a browser, only the web page's origin may read its replies or change anything (`CORS_ORIGINS`), which stops other web pages from using it but is not sign-in.

## Evals

[evals/questions.yaml](../evals/questions.yaml) holds 56 fixed questions over the [sample documents](../evals/corpus/SOURCES.md): 43 that they answer, each with the document, the words of the passage and the expected answer, and 13 close to them that they do not. A smoke set of 16 is what CI runs.

A run uses its own database (`cited_eval`, or `cited_eval_fake` with stand-ins), made next to yours and filled with the sample documents only, so that what you have added does not change the scores. It asks as the service person, through the same code as the web page.

| Score | Meaning |
|---|---|
| Retrieval recall@5 | Answerable questions whose expected passage is in the top five |
| Retrieval MRR | The average of 1 / (rank of the expected passage), 0 when it is not found |
| Answer accuracy | Answerable questions whose answer the judge (Claude Sonnet 5.5) marks correct |
| Every quote word for word | Answers in which every quote the model offered passed the check |
| Quotes the expected passage | Answers to answerable questions that cite it |
| Refusal precision | "I don't know" replies that were to unanswerable questions |
| Refusal recall | Unanswerable questions that got "I don't know" |

Each run writes a JSON and a Markdown report to `evals/reports/`, with cost and time per question, and the web page's Evaluation screen reads them. It stops once it has spent 2 dollars (`EVAL_MAX_COST_USD`). Reports from stand-ins (`fake-*`) and files named `*.local.*` are not kept in git.

`cited eval --update-readme` writes the results block in the README from the newest report that is of the full set, finished, and made with real models. It needs no keys and no database. A test fails if the block and the reports differ.

### Choosing the threshold

The threshold is the similarity, from 0 to 1, that the closest passage must reach before Claude is asked. The default is 0.35 (`ANSWER_THRESHOLD`), chosen before any real run.

1. Run `uv run cited eval`.
2. Read the "Threshold" table in the Markdown report. For each value it shows how many answerable questions would get through and how many unanswerable ones would be stopped. One run is enough for the whole table.
3. Take the highest value that still lets every answerable question through. Claude can still say "I don't know" to what gets through, so err low.
4. Set `ANSWER_THRESHOLD` in `backend/.env` and check it with another run.

`--threshold 0.4` tries a value for one run. Set the threshold again after changing the embedding model, because each model scores differently.

## Web page

The screens read everything through `frontend/lib/api`. Its types in `types.ts` are generated from the API's OpenAPI schema, never written by hand: after changing `backend/app/schemas.py`, run `npm run gen:api` in `frontend/` (or `make gen-api` from the root). CI fails if they are out of date.

`npm run dev` shows invented sample data unless `NEXT_PUBLIC_USE_MOCKS=0` is set in `frontend/.env.development.local`, which is not kept in git. The API is expected at `http://localhost:8000`; set `NEXT_PUBLIC_API_URL` for another address. A production build (`npm run build`) uses the API unless `NEXT_PUBLIC_USE_MOCKS=1` is set when it is built.

## Commands

### Running the services

| Command | From | Does |
|---|---|---|
| `docker compose up -d --wait db` | root | Postgres with pgvector on `127.0.0.1:5433` (`DB_PORT` changes the port) |
| `docker compose up --build` | root | The database and the API in containers, with the migrations applied. It reads `backend/.env` if there is one. |
| `uv run uvicorn app.main:app --reload` | `backend/` | The API on <http://localhost:8000>, restarting when the code changes |
| `uv run alembic upgrade head` | `backend/` | Bring the tables up to date |
| `npm run dev` | `frontend/` | The web page on <http://localhost:3000> |

`make eval` (with `ARGS="..."` for options) and `make gen-api` are shortcuts from the root, where `make` is installed.

### The `cited` command

Run as `uv run cited` from `backend/`. `--embedder voyage|fake` goes before the command and overrides `EMBEDDER`.

| Command | Does | Options |
|---|---|---|
| `ingest TARGET` | Add or update a file, a folder or a sitemap | `--max-pages N`: most pages of a sitemap. `--prefix /PATH`: only sitemap pages under it. `--group GROUP`: who may read them; repeat for more. |
| `search QUESTION` | The closest passages, with their ranks in both searches | `-k N`: how many. `--as PERSON`: with that person's access. |
| `ask QUESTION` | Answer a question, with citations | `--model MODEL`. `--as PERSON`. `--fake`: stand-ins, no keys. |
| `stats` | What is in the library | |
| `people` | The demo people, their groups and Slack links | `--link PERSON SLACK_USER_ID`: give a Slack user that person's access. |
| `slack` | Run the Slack bot until stopped | `--fake`: stand-ins, to try the set-up without AI keys. |
| `eval` | Run the question set and write a report | `--subset full\|smoke`. `--fake`. `--model MODEL`. `--threshold N`. `--note TEXT`: what changed. `--corpus DIR`, `--questions FILE`, `--reports DIR`. `--update-readme`: write the latest real run into the README instead. |
| `fetch` | Download the sample documents and check their hashes | `--dir DIR`. `--accept-changes`: take a changed page and record its new hash. |
| `seed-demo` | Fetch the sample documents and index them, with two for Drivers only | `--dir DIR`. `--accept-changes`. |

```sh
uv run cited ingest path/to/handbook.pdf
uv run cited ingest https://docs.gitlab.com/sitemap.xml --prefix /user/profile/ --max-pages 20
uv run cited ingest path/to/salary-bands.pdf --group managers --group people
uv run cited people --link elena U012ABCDEF
```

Without `--group`, a new document joins Everyone and one already there keeps its groups. A Slack user's id is in their Slack profile, under **Copy member ID**.

## Settings

Read from the environment, or from `backend/.env`. The defaults are in `backend/app/config.py`. Lists are written as JSON.

### Keys and services

| Name | Default | Meaning |
|---|---|---|
| `DATABASE_URL` | none, required | Where Postgres is. A `postgresql://` address is accepted. |
| `ANTHROPIC_API_KEY` | none | For answers and the eval's judge |
| `VOYAGE_API_KEY` | none | For embeddings |
| `SLACK_BOT_TOKEN`, `SLACK_APP_TOKEN` | none | For `cited slack` |
| `WEB_BASE_URL` | none | The web page's address, for links from Slack |

### Ingest and search

| Name | Default | Meaning |
|---|---|---|
| `EMBEDDER` | `voyage` | `fake` needs no key and only matches words |
| `EMBEDDING_MODEL` | `voyage-4` | |
| `EMBEDDING_DIM` | `1024` | Fixed when the table is made: see [Ingest](#ingest) |
| `VOYAGE_API_URL` | Voyage's address | |
| `EMBEDDING_BATCH_SIZE`, `EMBEDDING_BATCH_TOKENS` | `128`, `80000` | How much is sent in one request |
| `CHUNK_TARGET_TOKENS`, `CHUNK_MAX_TOKENS`, `CHUNK_OVERLAP_TOKENS` | `400`, `500`, `50` | Passage sizes |
| `SEARCH_CANDIDATES` | `20` | Taken from each of the two searches |
| `SEARCH_TOP_K` | `5` | Passages Claude reads |
| `RRF_K` | `60` | The constant in reciprocal rank fusion |
| `CRAWLER_USER_AGENT` | `docs-qa-crawler/0.1` | |
| `CRAWLER_DELAY_SECONDS`, `CRAWLER_MAX_PAGES`, `CRAWLER_MAX_BYTES` | `1`, `50`, `10000000` | The sitemap crawl's limits |

### Answering and evaluation

| Name | Default | Meaning |
|---|---|---|
| `ANSWERER` | `claude` | `fake` needs no key and copies sentences from the passages |
| `ANSWER_MODEL` | `claude-haiku-5-5` | |
| `ANSWER_MODELS` | Haiku 5.5 and Sonnet 5.5 | The models a request may ask for |
| `ANSWER_EFFORT`, `ANSWER_MAX_TOKENS` | `low`, `4000` | |
| `CLAUDE_TIMEOUT_SECONDS` | `60` | |
| `SERVER_FALLBACK_MODELS` | `["claude-sonnet-5-5"]` | For these, the API may retry a declined request on another model |
| `ANSWER_THRESHOLD`, `FAKE_ANSWER_THRESHOLD` | `0.35`, `0.15` | See [Choosing the threshold](#choosing-the-threshold) |
| `REFUSAL_PASSAGES` | `3` | Passages shown with "I don't know" |
| `QUOTE_MIN_WORDS` | `2` | A shorter quote backs nothing |
| `SOURCE_CONTEXT_CHARS` | `600` | Text shown around a cited passage |
| `JUDGE_MODEL`, `JUDGE_EFFORT`, `JUDGE_MAX_TOKENS` | `claude-sonnet-5-5`, `low`, `4000` | The eval's judge |
| `EVAL_MAX_COST_USD` | `2` | A run stops when it has spent this |
| `MODEL_PRICES` | list prices | US dollars per million tokens, as JSON. A model with no price is refused at start-up. |

### Web page and access

| Name | Default | Meaning |
|---|---|---|
| `CORS_ORIGINS` | `http://localhost:3000` | Origins that may call the API from a browser; several separated by commas |
| `ORGANISATION` | `Corvale Freight` | Shown on the screens |
| `EXAMPLE_QUESTIONS` | from the eval set | Questions offered on the Ask screen |
| `UPLOAD_MAX_BYTES` | `20000000` | |
| `HELP_CENTRE_SITEMAP_URL`, `HELP_CENTRE_PREFIX` | none | The help centre the Documents screen can sync, and the path to keep |
| `HELP_CENTRE_SYNC_MINUTES` | `0` | Sync it this often while the API runs; 0 means only when asked |
| `EVAL_REPORTS_DIR` | `evals/reports` | Where the Evaluation screen reads from |
| `DEMO_PERSON`, `SERVICE_PERSON` | `sam`, `eval` | See [Access by group](#access-by-group) |

### Demo mode

| Name | Default | Meaning |
|---|---|---|
| `DEMO_MODE` | `false` | Nothing can be changed, questions are limited, visitors see their own traces only |
| `DEMO_QUESTION_MAX_CHARS` | `400` | |
| `DEMO_RATE_WINDOW_SECONDS` | `600` | |
| `DEMO_VISITOR_QUESTIONS`, `DEMO_TOTAL_QUESTIONS` | `10`, `60` | Questions per window, from one visitor and from everyone |
| `DEMO_DAILY_SPEND_USD` | `1` | No more questions once the day has cost this |
| `DEMO_TRACE_DAYS` | `30` | Older traces are deleted |
| `REPOSITORY_URL` | this repository | What `GET /about` tells the page |

The web page has its own three: `NEXT_PUBLIC_API_URL`, `NEXT_PUBLIC_USE_MOCKS` (`1` for sample data) and `NEXT_PUBLIC_MOCK_DEMO` (`1` to see the demo-mode screens with sample data).

## API routes

With the API running, <http://localhost:8000/docs> lists them. Every route answers for the person named in `X-Demo-Person`, or for `DEMO_PERSON` without one.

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
| `GET /health` | `ok` when the API can reach its database |

In demo mode `POST /ask` may refuse a question (429), every other change is refused (403), and the trace routes show only the questions sent with the same `X-Visitor-Id`.

Settings saved on the web page are used by it and by `cited ask`. They win over `ANSWER_MODEL`, `ANSWER_THRESHOLD` and `SEARCH_TOP_K`, except that a threshold saved while another embedding model was in use is ignored. Eval runs use the environment, not the saved settings.
