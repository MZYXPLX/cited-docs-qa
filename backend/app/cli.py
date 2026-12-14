"""The `cited` command: ingest documents, search them, ask questions, run the eval and fetch the
sample corpus."""

import argparse
import logging
import sys
from collections import Counter
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path

from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError, ProgrammingError
from sqlalchemy.orm import Session

from app import corpus, evaluation
from app.answer import build_pipeline
from app.claude import ClaudeError
from app.config import Settings, get_settings
from app.crawl import CrawlError, PageFailure, PoliteClient, crawl_sitemap
from app.db import get_engine
from app.embeddings import EmbeddingError, get_embedder
from app.ingest import Ingestor, Outcome, ingest_path
from app.loaders import LoaderError
from app.loaders.html import load_html
from app.models import Chunk, Document
from app.schemas import Answer, Passage
from app.search import Hit, hybrid_search


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s: %(message)s")
    for stream in (sys.stdout, sys.stderr):
        # Documents are full of curly quotes, which a redirected Windows stream cannot take.
        stream.reconfigure(encoding="utf-8", errors="replace")

    try:
        if args.command == "fetch":
            settings = _settings(args, database=False)
            return _fetch(settings, args.dir, args.accept_changes)
        settings = _settings(args)
        if args.command == "ingest":
            return _ingest(settings, args.target, args.max_pages, args.prefix)
        if args.command == "search":
            return _search(settings, args.question, args.k or settings.search_top_k)
        if args.command == "ask":
            return _ask(settings, args.question, args.model, args.fake)
        if args.command == "eval":
            return _eval(settings, args)
        return _stats()
    except ValidationError as error:
        fields = ", ".join(
            str(e["loc"][0]).upper() if e["loc"] else e["msg"] for e in error.errors()
        )
        return _fail(f"Settings are missing or wrong ({fields}). See backend/.env.example.")
    except OperationalError:
        return _fail("Cannot reach the database. Is it running? (docker compose up -d db)")
    except ProgrammingError as error:
        if "does not exist" in str(error.orig):
            return _fail("The database has no tables yet. Run: uv run alembic upgrade head")
        raise
    except (
        ClaudeError,
        CrawlError,
        EmbeddingError,
        LoaderError,
        evaluation.EvalError,
        ValueError,  # includes an unknown model
        OSError,
    ) as error:
        return _fail(str(error))


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="cited", description="Cited document search.")
    parser.add_argument(
        "--embedder",
        choices=["voyage", "fake"],
        help="override EMBEDDER; 'fake' needs no key and only matches words",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    ingest = commands.add_parser("ingest", help="add or update documents")
    ingest.add_argument("target", help="a file, a folder or the address of a sitemap")
    ingest.add_argument("--max-pages", type=int, help="most pages to read from a sitemap")
    ingest.add_argument("--prefix", help="only sitemap pages whose path starts with this")

    search = commands.add_parser("search", help="find the passages closest to a question")
    search.add_argument("question")
    search.add_argument("-k", type=int, help="number of passages")

    ask = commands.add_parser("ask", help="answer a question, with citations")
    ask.add_argument("question")
    ask.add_argument("--model", help="the answer model, if not the default")
    ask.add_argument(
        "--fake",
        action="store_true",
        help="use the stand-in embedder and answerer, which need no keys",
    )

    commands.add_parser("stats", help="what is in the library")

    run = commands.add_parser("eval", help="run the question set and write a report")
    run.add_argument("--subset", choices=["full", "smoke"], default="full")
    run.add_argument(
        "--fake", action="store_true", help="stand-ins for every model: tests the harness only"
    )
    run.add_argument("--model", help="the answer model, if not the default")
    run.add_argument("--threshold", type=float, help="try another 'I don't know' threshold, 0 to 1")
    run.add_argument("--note", default="", help="what changed since the last run")
    run.add_argument("--corpus", type=Path, default=corpus.DEFAULT_DIRECTORY)
    run.add_argument("--questions", type=Path, default=evaluation.QUESTIONS)
    run.add_argument("--reports", type=Path, default=evaluation.REPORTS)

    fetch = commands.add_parser("fetch", help="download and check the sample corpus")
    fetch.add_argument("--dir", type=Path, default=corpus.DEFAULT_DIRECTORY)
    fetch.add_argument(
        "--accept-changes",
        action="store_true",
        help="save sources that no longer match and record their new hashes",
    )
    return parser


def _settings(args: argparse.Namespace, *, database: bool = True) -> Settings:
    # Downloading needs no database, so do not insist on one being configured.
    settings = get_settings() if database else Settings(database_url="unused")
    if args.embedder:
        settings = settings.model_copy(update={"embedder": args.embedder})
    return settings


def _fail(message: str) -> int:
    print(f"Error: {message}", file=sys.stderr)
    return 2


# Ingest


def _ingest(settings: Settings, target: str, max_pages: int | None, prefix: str | None) -> int:
    if prefix and not prefix.startswith("/"):
        # Git Bash on Windows rewrites a leading "/" into a folder path.
        return _fail(f"--prefix must be a path starting with '/', not '{prefix}'.")
    ingestor = Ingestor(get_engine(), get_embedder(settings), settings)
    if target.startswith(("http://", "https://")):
        outcomes = _from_sitemap(
            ingestor, settings, target, max_pages or settings.crawler_max_pages, prefix
        )
    else:
        outcomes = ingest_path(ingestor, Path(target))

    counts: Counter[str] = Counter()
    tokens = 0
    for outcome in outcomes:
        counts[outcome.status] += 1
        tokens += outcome.tokens
        passages = f"passages: {outcome.chunks}" if outcome.chunks else ""
        detail = outcome.reason or passages
        print(f"{outcome.status:<9}  {outcome.source}" + (f"  ({detail})" if detail else ""))

    if not counts:
        return _fail(f"Nothing to ingest at {target}.")
    summary = ", ".join(f"{counts[s]} {s}" for s in ("added", "updated", "unchanged", "failed"))
    print(f"\n{summary}. Embedding tokens: {tokens}.")
    return 1 if counts["failed"] else 0


def _from_sitemap(
    ingestor: Ingestor, settings: Settings, url: str, max_pages: int, prefix: str | None
) -> Iterator[Outcome]:
    client = PoliteClient(settings)
    for page in crawl_sitemap(client, url, max_pages=max_pages, prefix=prefix):
        if isinstance(page, PageFailure):
            yield ingestor.record_failure(
                source=page.url, title=page.url, kind="help-page", reason=page.reason, url=page.url
            )
            continue
        try:
            loaded = load_html(page.content, source=page.url, fallback_title=page.url)
        except LoaderError as error:
            yield ingestor.record_failure(
                source=page.url, title=page.url, kind="help-page", reason=str(error), url=page.url
            )
            continue
        yield ingestor.ingest(replace(loaded, kind="help-page", url=page.url))


# Search and stats


def _search(settings: Settings, question: str, limit: int) -> int:
    if not question.strip() or limit < 1:
        return _fail("Give a question, and -k of at least 1.")
    embedder = get_embedder(settings)
    with Session(get_engine()) as session:
        result = hybrid_search(
            session,
            embedder,
            question,
            limit=limit,
            candidates=max(settings.search_candidates, limit),
            rrf_k=settings.rrf_k,
        )
    if not result.hits:
        print(f"Nothing found. Has anything been ingested with {embedder.model}?")
        return 0

    for number, hit in enumerate(result.hits, start=1):
        place = f"page {hit.page}" if hit.page else hit.heading
        print(f"{number}. {hit.title}" + (f", {place}" if place else ""))
        ranks = [f"score {hit.score:.4f}"]
        if hit.vector_rank:
            ranks.append(f"vector #{hit.vector_rank} (cosine {hit.similarity:.3f})")
        if hit.text_rank:
            ranks.append(f"full text #{hit.text_rank}")
        print(f"   {', '.join(ranks)}")
        print(f"   {hit.url or hit.source}")
        print("".join(f"   | {line}\n" for line in hit.text.splitlines()))

    if result.best_similarity is not None:
        print(f"Best cosine similarity: {result.best_similarity:.3f} ({embedder.model})")
    _credit(result.hits)
    return 0


def _credit(hits: list[Hit]) -> None:
    """The credit lines the sample documents' licences ask for."""
    for line in dict.fromkeys(hit.attribution for hit in hits if hit.attribution):
        print(line)


def _stats() -> int:
    with Session(get_engine()) as session:
        rows = session.execute(
            select(Document.status, Document.kind, func.count()).group_by(
                Document.status, Document.kind
            )
        ).all()
        passages, size = session.execute(
            select(func.count(), func.coalesce(func.sum(Chunk.token_count), 0))
        ).one()
        models = session.execute(
            select(Document.embedding_model, func.count(), func.sum(Document.embedding_tokens))
            .where(Document.embedding_model.is_not(None))
            .group_by(Document.embedding_model)
        ).all()
        failed = session.execute(
            select(Document.source, Document.status_reason)
            .where(Document.status == "failed")
            .order_by(Document.source)
        ).all()

    statuses: Counter[str] = Counter()
    kinds: Counter[str] = Counter()
    for status, kind, count in rows:
        statuses[status] += count
        kinds[kind] += count
    print(f"Documents: {statuses.total()}")
    for label, counts in (("by status", statuses), ("by kind", kinds)):
        if counts:
            print(f"  {label}: " + ", ".join(f"{k} {v}" for k, v in sorted(counts.items())))
    print(f"Passages: {passages} (about {size} tokens)")
    for model, documents, tokens in models:
        print(f"Embedded with {model}: {documents} documents, {tokens} tokens")
    for source, reason in failed:
        print(f"Failed: {source}: {reason}")
    return 0


# Ask


def _ask(settings: Settings, question: str, model: str | None, fake: bool) -> int:
    if not question.strip():
        return _fail("Give a question.")
    if fake:
        settings = settings.model_copy(update={"embedder": "fake", "answerer": "fake"})
    pipeline = build_pipeline(get_engine(), settings)
    outcome = pipeline.ask(question, channel="cli", model=model)
    reply = outcome.result

    if isinstance(reply, Answer):
        for sentence in reply.sentences:
            print(sentence.text, "".join(f"[{marker}]" for marker in sentence.markers))
        print()
        for citation in reply.citations:
            _print_passage(f"[{citation.marker}]", citation, outcome.hits)
    else:
        print("I don't know.")
        print(reply.reason)
        if reply.closest:
            print("\nClosest passages:")
        for number, passage in enumerate(reply.closest, start=1):
            _print_passage(f"{number}.", passage, outcome.hits)

    if not outcome.hits:
        print(f"Has anything been ingested with {pipeline.embedder.model}?")
    shown = reply.citations if isinstance(reply, Answer) else reply.closest
    ids = {passage.chunk_id for passage in shown}
    _credit([hit for hit in outcome.hits if hit.chunk_id in ids])
    trace = reply.trace
    seconds = sum(trace.latency_ms.model_dump().values()) / 1000
    wrote = outcome.model or "no model asked"
    print(f"\n{wrote}. Cost ${trace.cost_usd:.5f}. Time {seconds:.2f} s.")
    return 0


def _print_passage(label: str, passage: Passage, hits: list[Hit]) -> None:
    place = f"page {passage.page}" if passage.page else passage.heading
    print(f"{label} {passage.document_title}" + (f", {place}" if place else ""))
    print(f'    "{" ".join(passage.quote.split())}"')
    hit = next(hit for hit in hits if hit.chunk_id == passage.chunk_id)
    print(f"    {hit.url or hit.source}")


# Eval


def _eval(settings: Settings, args: argparse.Namespace) -> int:
    if args.threshold is not None:
        if not 0 <= args.threshold <= 1:
            return _fail("--threshold is from 0 to 1.")
        settings = settings.model_copy(
            update={"answer_threshold": args.threshold, "fake_answer_threshold": args.threshold}
        )
    items = evaluation.load_questions(args.questions, args.subset)
    if not items:
        return _fail(f"No questions in the {args.subset} set of {args.questions}.")
    pipeline, judge = evaluation.make_eval(settings, fake=args.fake, corpus_directory=args.corpus)
    try:
        report = evaluation.run_eval(
            pipeline,
            judge,
            items,
            corpus_directory=args.corpus,
            subset=args.subset,
            fake=args.fake,
            model=args.model,
            note=args.note,
            progress=lambda line: print(line, flush=True),
        )
    finally:
        pipeline.engine.dispose()
    json_path, markdown_path = evaluation.write_report(report, args.reports)

    # The Markdown report down to its per-question table is the summary.
    print()
    print(evaluation.markdown(report).split("\n## Threshold")[0])
    print(f"Reports: {markdown_path}\n         {json_path}")
    return 0 if report.complete else 1


# Fetch


def _fetch(settings: Settings, directory: Path, accept_changes: bool) -> int:
    counts: Counter[str] = Counter()
    changed: list[str] = []
    total = 0
    client = PoliteClient(settings)
    for result in corpus.fetch(directory, client, accept_changes=accept_changes):
        counts[result.status] += 1
        total += result.size_bytes
        if result.status == "failed":
            detail = f"{result.source.url}  ({result.error})"
        elif result.status == "changed":
            changed.append(result.source.url)
            detail = f"{result.source.file}  (does not match its hash; not saved)"
        else:
            detail = f"{result.source.file}  ({result.size_bytes / 1000:.0f} kB)"
        print(f"{result.status:<9}{detail}")

    statuses = ("present", "fetched", "accepted", "changed", "failed")
    summary = ", ".join(f"{counts[s]} {s}" for s in statuses)
    print(f"\n{summary}. {total / 1_000_000:.2f} MB in {directory}.")
    if changed:
        print("\nChanged upstream since their hashes were recorded:")
        print("".join(f"  {url}\n" for url in changed), end="")
        print("To take the new versions, run: uv run cited fetch --accept-changes")
    return 1 if counts["changed"] or counts["failed"] else 0
