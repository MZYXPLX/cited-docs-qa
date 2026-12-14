from collections.abc import Sequence

from conftest import FIXTURES
from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session

from app.config import Settings
from app.embeddings import Embeddings, FakeEmbedder
from app.ingest import Ingestor
from app.loaders import LoadedDocument, load_bytes
from app.models import Chunk, Document


class CountingEmbedder(FakeEmbedder):
    calls = 0
    fail = False

    def embed_documents(self, texts: Sequence[str]) -> Embeddings:
        self.calls += 1
        if self.fail:
            raise RuntimeError("the embedding service is down")
        return super().embed_documents(texts)


def markdown(body: str) -> LoadedDocument:
    return load_bytes(body.encode(), name="notes.md", source="notes.md")


def stored(engine: Engine) -> tuple[Document, list[Chunk]]:
    with Session(engine) as session:
        document = session.scalars(select(Document)).one()
        _ = document.content
        chunks = list(session.scalars(select(Chunk).order_by(Chunk.ordinal)))
        return document, chunks


def test_every_stored_passage_is_a_verbatim_slice(engine: Engine, settings: Settings) -> None:
    ingestor = Ingestor(engine, FakeEmbedder(settings.embedding_dim), settings)
    name = "staff-handbook.md"
    loaded = load_bytes((FIXTURES / "library" / name).read_bytes(), name=name, source=name)

    outcome = ingestor.ingest(loaded)

    document, chunks = stored(engine)
    assert (outcome.status, outcome.chunks) == ("added", len(chunks))
    assert outcome.tokens > 0
    assert (document.status, document.status_reason) == ("ready", None)
    assert document.embedding_tokens == outcome.tokens
    assert document.content == loaded.text
    assert [c.ordinal for c in chunks] == list(range(len(chunks)))
    for chunk in chunks:
        assert chunk.text == document.content[chunk.start_offset : chunk.end_offset]
    assert "Holiday > Carrying days over" in {c.heading_path for c in chunks}


def test_an_unchanged_document_is_skipped(engine: Engine, settings: Settings) -> None:
    embedder = CountingEmbedder(settings.embedding_dim)
    ingestor = Ingestor(engine, embedder, settings)
    ingestor.ingest(markdown("# Notes\n\nThe gate code changes monthly."))
    first, _ = stored(engine)

    again = ingestor.ingest(markdown("# Notes\n\nThe gate code changes monthly."))

    second, _ = stored(engine)
    assert again.status == "unchanged"
    assert embedder.calls == 1
    assert second.synced_at > first.synced_at


def test_a_changed_document_replaces_its_passages(engine: Engine, settings: Settings) -> None:
    ingestor = Ingestor(engine, FakeEmbedder(settings.embedding_dim), settings)
    ingestor.ingest(markdown("# Notes\n\nThe gate code changes monthly."))

    outcome = ingestor.ingest(markdown("# Notes\n\nThe gate code changes weekly."))

    _, chunks = stored(engine)
    assert outcome.status == "updated"
    assert [c.text for c in chunks] == ["Notes\n\nThe gate code changes weekly."]


def test_new_chunk_sizes_index_the_same_text_again(engine: Engine, settings: Settings) -> None:
    embedder = CountingEmbedder(settings.embedding_dim)
    loaded = markdown("# Notes\n\nThe gate code changes monthly.")
    Ingestor(engine, embedder, settings).ingest(loaded)
    smaller = settings.model_copy(update={"chunk_target_tokens": 200})

    outcome = Ingestor(engine, embedder, smaller).ingest(loaded)

    assert outcome.status == "updated"
    assert embedder.calls == 2


def test_a_failure_is_recorded_and_the_last_good_passages_stay(
    engine: Engine, settings: Settings
) -> None:
    embedder = CountingEmbedder(settings.embedding_dim)
    ingestor = Ingestor(engine, embedder, settings)
    ingestor.ingest(markdown("# Notes\n\nThe gate code changes monthly."))
    changed = markdown("# Notes\n\nThe gate code changes weekly.")

    embedder.fail = True
    failed = ingestor.ingest(changed)

    document, chunks = stored(engine)
    assert (failed.status, failed.reason) == ("failed", "the embedding service is down")
    assert (document.status, document.status_reason) == ("failed", failed.reason)
    assert [c.text for c in chunks] == ["Notes\n\nThe gate code changes monthly."]

    embedder.fail = False
    assert ingestor.ingest(changed).status == "updated"
    document, _ = stored(engine)
    assert (document.status, document.status_reason) == ("ready", None)


def test_a_document_that_cannot_be_read_is_listed_as_failed(
    engine: Engine, settings: Settings
) -> None:
    ingestor = Ingestor(engine, FakeEmbedder(settings.embedding_dim), settings)

    for reason in ("first reason", "second reason"):
        ingestor.record_failure(source="x.pdf", title="x.pdf", kind="pdf", reason=reason)

    document, chunks = stored(engine)
    assert (document.status, document.status_reason, chunks) == ("failed", "second reason", [])
    with Session(engine) as session:
        assert session.scalar(select(func.count()).select_from(Document)) == 1
