"""The `cited` command: ingest documents, search them, ask questions, list the demo people, run
the Slack bot and the eval, fetch the sample corpus and fill a demo with it."""

import argparse
import logging
import sys
from collections import Counter
from collections.abc import Iterable
from pathlib import Path

from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError, ProgrammingError
from sqlalchemy.orm import Session

from app import access, answer_settings, corpus, evaluation, slack_bot
from app.answer import build_pipeline
from app.claude import ClaudeError
from app.config import Settings, get_settings
from app.crawl import CrawlError, PoliteClient
from app.db import get_engine
from app.embeddings import EmbeddingError, get_embedder
from app.ingest import Ingestor, Outcome, ingest_path, ingest_sitemap
from app.loaders import LoaderError
from app.models import Chunk, Document, Group, Person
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
        if args.command == "eval" and args.update_readme:
            return _update_readme(args.reports)
        settings = _settings(args)
        if args.command == "seed-demo":
            return _seed_demo(settings, args.dir, args.accept_changes)
        if args.command == "ingest":
            return _ingest(settings, args.target, args.max_pages, args.prefix, args.groups)
        if args.command == "search":
            return _search(settings, args.question, args.k or settings.search_top_k, args.person)
        if args.command == "ask":
            return _ask(settings, args.question, args.model, args.fake, args.person)
        if args.command == "slack":
            return _slack(settings, args.fake)
        if args.command == "eval":
            return _eval(settings, args)
        if args.command == "people":
            return _people(args.link)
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
        slack_bot.SlackError,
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

    ingest = commands.add_parser(
        "ingest",
        help="add or update documents; a folder or sitemap read again removes what it no "
        "longer lists",
    )
    ingest.add_argument("target", help="a file, a folder or the address of a sitemap")
    ingest.add_argument("--max-pages", type=int, help="most pages to read from a sitemap")
    ingest.add_argument("--prefix", help="only sitemap pages whose path starts with this")
    ingest.add_argument(
        "--group",
        action="append",
        dest="groups",
        metavar="GROUP",
        help="a group that may read the documents; repeat for more. Without it, new documents "
        "join 'everyone' and others keep their groups",
    )

    as_person = {
        "dest": "person",
        "metavar": "PERSON",
        "help": "search with this person's access (see: cited people); by default, the service "
        "person's, which reads every document that has a group",
    }
    search = commands.add_parser("search", help="find the passages closest to a question")
    search.add_argument("question")
    search.add_argument("-k", type=int, help="number of passages")
    search.add_argument("--as", **as_person)

    ask = commands.add_parser("ask", help="answer a question, with citations")
    ask.add_argument("question")
    ask.add_argument("--model", help="the answer model, if not the default")
    ask.add_argument("--as", **as_person)
    ask.add_argument(
        "--fake",
        action="store_true",
        help="use the stand-in embedder and answerer, which need no keys",
    )

    commands.add_parser("stats", help="what is in the library")

    people = commands.add_parser("people", help="the demo people, their groups and Slack links")
    people.add_argument(
        "--link",
        nargs=2,
        metavar=("PERSON", "SLACK_USER_ID"),
        help="answer this Slack user with this person's access",
    )

    slack = commands.add_parser("slack", help="run the Slack bot until stopped")
    slack.add_argument(
        "--fake",
        action="store_true",
        help="use the stand-in embedder and answerer, to try the Slack set-up without AI keys",
    )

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
    run.add_argument(
        "--update-readme",
        action="store_true",
        help="instead of a run: write the results of the latest full run with real models into "
        "README.md; needs no keys and no database",
    )

    fetch = commands.add_parser("fetch", help="download and check the sample corpus")
    seed = commands.add_parser(
        "seed-demo",
        help="fetch the sample corpus and index it, with some documents for some groups only; "
        "safe to run again",
    )
    for command in (fetch, seed):
        command.add_argument("--dir", type=Path, default=corpus.DEFAULT_DIRECTORY)
        command.add_argument(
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


def _ingest(
    settings: Settings,
    target: str,
    max_pages: int | None,
    prefix: str | None,
    groups: list[str] | None,
) -> int:
    if prefix and not prefix.startswith("/"):
        # Git Bash on Windows rewrites a leading "/" into a folder path.
        return _fail(f"--prefix must be a path starting with '/', not '{prefix}'.")
    if groups:
        with Session(get_engine()) as session:
            if unknown := access.unknown_groups(session, groups):
                known = ", ".join(access.group_ids(session))
                return _fail(f"No such group: {', '.join(unknown)}. The groups are: {known}.")
    ingestor = Ingestor(get_engine(), get_embedder(settings), settings)
    if target.startswith(("http://", "https://")):
        outcomes = ingest_sitemap(
            ingestor,
            PoliteClient(settings),
            target,
            max_pages=max_pages or settings.crawler_max_pages,
            prefix=prefix,
            groups=groups,
        )
    else:
        outcomes = ingest_path(ingestor, Path(target), groups=groups)
    return _report(outcomes, target)


def _report(outcomes: Iterable[Outcome], target: str) -> int:
    """A line for each document as it is indexed, and the totals."""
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
    statuses = ("added", "updated", "unchanged", "failed", "removed")
    summary = ", ".join(f"{counts[s]} {s}" for s in statuses)
    print(f"\n{summary}. Embedding tokens: {tokens}.")
    return 1 if counts["failed"] else 0


# The demo


def _seed_demo(settings: Settings, directory: Path, accept_changes: bool) -> int:
    """Fill a demo's library: the sample corpus, with a few documents for some groups only.
    Run again, it indexes only what has changed."""
    embedder = get_embedder(settings)  # before downloading, so that a missing key shows at once
    if _fetch(settings, directory, accept_changes):
        return _fail("Not every document could be fetched, so none was indexed.")
    print()
    ingestor = Ingestor(get_engine(), embedder, settings)
    outcomes = ingest_path(ingestor, directory, groups_by_address=corpus.DEMO_GROUPS)
    if code := _report(outcomes, str(directory)):
        return code
    with Session(get_engine()) as session:
        names = {group.id: group.name for group in session.scalars(select(Group))}
        titles = session.execute(
            select(Document.source, Document.title).where(Document.source.in_(corpus.DEMO_GROUPS))
        ).all()
    print("\nNot for everyone:")
    for source, title in sorted(titles, key=lambda row: row.title):
        print(f"  {title}: {', '.join(names[g] for g in corpus.DEMO_GROUPS[source])}")
    return 0


# Search and stats


def _reader(session: Session, settings: Settings, person: str | None) -> access.Reader:
    if person is None:
        return access.service_reader(session, settings)
    reader = access.find_reader(session, person)
    if reader is None:
        raise ValueError(f"There is no person '{person}'. See: uv run cited people")
    return reader


def _search(settings: Settings, question: str, limit: int, person: str | None) -> int:
    if not question.strip() or limit < 1:
        return _fail("Give a question, and -k of at least 1.")
    embedder = get_embedder(settings)
    with Session(get_engine()) as session:
        result = hybrid_search(
            session,
            embedder,
            question,
            reader=_reader(session, settings, person),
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


def _ask(
    settings: Settings, question: str, model: str | None, fake: bool, person: str | None
) -> int:
    if not question.strip():
        return _fail("Give a question.")
    if fake:
        settings = _stand_ins(settings)
    pipeline = build_pipeline(get_engine(), settings)
    with Session(pipeline.engine) as session:
        tuning = answer_settings.current(session, settings, pipeline.embedder.model)
        reader = _reader(session, settings, person)
    outcome = pipeline.ask(question, channel="cli", reader=reader, model=model, tuning=tuning)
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


# People


def _people(link: list[str] | None) -> int:
    with Session(get_engine()) as session:
        if link:
            person_id, slack_user_id = link
            person = session.get(Person, person_id)
            if person is None or person.is_service:
                return _fail(f"There is no demo person '{person_id}'.")
            # A Slack user answers to one person at most.
            for other in session.scalars(
                select(Person).where(Person.slack_user_id == slack_user_id)
            ):
                other.slack_user_id = None
            session.flush()
            person.slack_user_id = slack_user_id
            session.commit()
            print(f"Slack user {slack_user_id} now asks as {person.name}.\n")

        names = {group.id: group.name for group in session.scalars(select(Group))}
        for person in session.scalars(select(Person).order_by(Person.is_service, Person.name)):
            role = "service" if person.is_service else "admin" if person.is_admin else ""
            print(f"{person.id:<8} {person.name}" + (f" ({role})" if role else ""))
            print(f"         groups: {', '.join(names[g.id] for g in person.groups) or 'none'}")
            if person.slack_user_id:
                print(f"         Slack user: {person.slack_user_id}")
    print("\nA Slack user who is not linked to anyone reads what 'Everyone' may read.")
    return 0


# Slack


def _slack(settings: Settings, fake: bool) -> int:
    slack_bot.run(_stand_ins(settings) if fake else settings)
    return 0


def _stand_ins(settings: Settings) -> Settings:
    return settings.model_copy(update={"embedder": "fake", "answerer": "fake"})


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


def _update_readme(reports: Path) -> int:
    text, report = evaluation.readme_with_results(evaluation.README, reports)
    evaluation.README.write_bytes(text.encode("utf-8"))
    if report is None:
        print(f"No full run with real models in {reports}. The README says so.")
    else:
        print(f"The README shows run {report.run_id}.")
    return 0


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
