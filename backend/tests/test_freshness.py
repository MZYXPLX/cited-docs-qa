"""Keeping the library current: a folder or sitemap read again indexes what changed, skips what
did not and removes what is gone; new documents join "Everyone"; the help centre can be synced
on a schedule."""

import asyncio
from collections.abc import Callable, Iterable, Sequence
from pathlib import Path

import httpx
import pytest
from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session

from app import crawl
from app.access import EVERYONE, set_document_groups
from app.config import Settings
from app.crawl import PoliteClient
from app.embeddings import Embeddings, FakeEmbedder
from app.ingest import Ingestor, Outcome, ingest_path, ingest_sitemap
from app.models import Chunk, Document
from app.sync import Syncer, SyncJob, sync_every

HOST = "https://help.example.test"


class CountingEmbedder(FakeEmbedder):
    """Notes how many passages it was asked to embed."""

    def __init__(self, dimension: int) -> None:
        super().__init__(dimension)
        self.embedded = 0

    def embed_documents(self, texts: Sequence[str]) -> Embeddings:
        self.embedded += len(texts)
        return super().embed_documents(texts)


@pytest.fixture
def ingestor(engine: Engine, settings: Settings) -> Ingestor:
    return Ingestor(engine, CountingEmbedder(settings.embedding_dim), settings)


def write(folder: Path, name: str, text: str) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    path.write_text(f"# {path.stem.title()}\n\n{text}\n", encoding="utf-8")
    return path


def statuses(outcomes: Iterable[Outcome]) -> dict[str, str]:
    return {Path(o.source).name: o.status for o in outcomes}


def documents(engine: Engine) -> dict[str, Document]:
    with Session(engine) as session:
        return {Path(d.source).name: d for d in session.scalars(select(Document))}


def groups_of(engine: Engine, name: str) -> list[str]:
    with Session(engine) as session:
        document = session.scalars(select(Document).where(Document.source.endswith(name))).one()
        return [group.id for group in document.groups]


# Folders


def test_a_folder_read_again_indexes_changes_skips_the_rest_and_removes_what_is_gone(
    engine: Engine, ingestor: Ingestor, tmp_path: Path
) -> None:
    folder = tmp_path / "policies"
    write(folder, "leave.md", "Book leave two weeks ahead.")
    write(folder, "parking.md", "Park in bays one to ten.")
    gone = write(folder, "canteen.md", "The canteen opens at noon.")
    assert set(statuses(ingest_path(ingestor, folder)).values()) == {"added"}
    embedder = ingestor._embedder
    assert isinstance(embedder, CountingEmbedder)
    first = documents(engine)
    embedder.embedded = 0

    write(folder, "parking.md", "Park in bays one to twelve.")
    gone.unlink()
    again = statuses(ingest_path(ingestor, folder))

    assert again == {
        "leave.md": "unchanged",
        "parking.md": "updated",
        "canteen.md": "removed",
    }
    assert embedder.embedded == 1  # only the changed document's one passage
    now = documents(engine)
    assert set(now) == {"leave.md", "parking.md"}
    with Session(engine) as session:
        orphans = session.scalar(
            select(func.count()).where(Chunk.document_id == first["canteen.md"].id)
        )
    assert orphans == 0
    # Read again, but only the changed one has new text.
    assert now["leave.md"].updated_at == first["leave.md"].updated_at
    assert now["leave.md"].synced_at > first["leave.md"].synced_at
    assert now["parking.md"].updated_at > first["parking.md"].updated_at


def test_a_sync_removes_only_what_its_own_folder_listed(
    engine: Engine, ingestor: Ingestor, tmp_path: Path
) -> None:
    write(tmp_path / "a", "leave.md", "Book leave two weeks ahead.")
    write(tmp_path / "b", "parking.md", "Park in bays one to ten.")
    single = write(tmp_path / "c", "canteen.md", "The canteen opens at noon.")
    for target in (tmp_path / "a", tmp_path / "b", single):
        list(ingest_path(ingestor, target))

    (tmp_path / "b" / "parking.md").unlink()
    assert statuses(ingest_path(ingestor, tmp_path / "a")) == {"leave.md": "unchanged"}
    assert set(documents(engine)) == {"leave.md", "parking.md", "canteen.md"}

    assert statuses(ingest_path(ingestor, tmp_path / "b")) == {"parking.md": "removed"}
    # A file ingested on its own is not in any folder's care, so no sync removes it.
    assert set(documents(engine)) == {"leave.md", "canteen.md"}


def test_new_documents_join_everyone_and_keep_the_groups_they_are_given(
    engine: Engine, ingestor: Ingestor, tmp_path: Path
) -> None:
    folder = tmp_path / "policies"
    write(folder, "leave.md", "Book leave two weeks ahead.")
    (folder / "broken.pdf").write_bytes(b"not a pdf")
    list(ingest_path(ingestor, folder))
    assert groups_of(engine, "leave.md") == groups_of(engine, "broken.pdf") == [EVERYONE]

    with Session(engine) as session:
        leave = documents(engine)["leave.md"]
        set_document_groups(session, leave.id, ["managers"])
        session.commit()
    write(folder, "leave.md", "Book leave three weeks ahead.")
    list(ingest_path(ingestor, folder))
    assert groups_of(engine, "leave.md") == ["managers"]  # a changed document keeps its groups

    list(ingest_path(ingestor, folder, groups=["drivers", "people"]))
    assert groups_of(engine, "leave.md") == ["drivers", "people"]


# Sitemaps


def site(*paths: str, settings: Settings) -> tuple[PoliteClient, Callable[..., None]]:
    """A help centre whose pages can be changed between reads."""
    pages: dict[str, str] = {}

    def publish(*listed: str) -> None:
        pages.clear()
        for path in listed:
            pages[f"{HOST}/{path}"] = f"<main><h1>{path}</h1><p>All about {path}.</p></main>"
        locations = "".join(f"<url><loc>{HOST}/{path}</loc></url>" for path in listed)
        pages[f"{HOST}/sitemap.xml"] = f"<urlset>{locations}</urlset>"

    def serve(request: httpx.Request) -> httpx.Response:
        body = pages.get(str(request.url))
        if body is None:
            return httpx.Response(404)
        kind = "application/xml" if request.url.path.endswith(".xml") else "text/html"
        return httpx.Response(200, text=body, headers={"content-type": kind})

    publish(*paths)
    client = httpx.Client(transport=httpx.MockTransport(serve))
    return PoliteClient(settings, client=client, sleep=lambda _: None), publish


def sync(ingestor: Ingestor, client: PoliteClient, prefix: str | None = None) -> dict[str, str]:
    outcomes = ingest_sitemap(ingestor, client, f"{HOST}/sitemap.xml", max_pages=10, prefix=prefix)
    return {o.source.removeprefix(f"{HOST}/"): o.status for o in outcomes}


def test_a_page_the_sitemap_no_longer_lists_is_removed(
    engine: Engine, ingestor: Ingestor, settings: Settings
) -> None:
    client, publish = site("leave", "parking", settings=settings)
    assert sync(ingestor, client) == {"leave": "added", "parking": "added"}

    publish("leave")
    assert sync(ingestor, client) == {"leave": "unchanged", "parking": "removed"}
    assert [d.title for d in documents(engine).values()] == ["leave"]


def test_pages_past_the_page_limit_are_kept_but_not_read(
    engine: Engine, ingestor: Ingestor, settings: Settings
) -> None:
    client, _ = site("leave", "parking", settings=settings)
    sync(ingestor, client)

    outcomes = ingest_sitemap(ingestor, client, f"{HOST}/sitemap.xml", max_pages=1)

    assert [o.status for o in outcomes] == ["unchanged"]
    assert len(documents(engine)) == 2


def test_a_sitemap_read_only_in_part_removes_nothing(
    engine: Engine, ingestor: Ingestor, settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    client, publish = site("leave", "parking", settings=settings)
    sync(ingestor, client)
    publish("leave")
    monkeypatch.setattr(crawl, "_MAX_LISTED", 1)  # the listing is cut short

    assert "removed" not in sync(ingestor, client).values()
    assert len(documents(engine)) == 2


def test_the_same_sitemap_under_two_prefixes_keeps_each_ones_pages(
    engine: Engine, ingestor: Ingestor, settings: Settings
) -> None:
    client, _ = site("leave/one", "leave/two", "pay/one", settings=settings)
    sync(ingestor, client, prefix="/leave/")
    sync(ingestor, client, prefix="/pay/")

    assert sync(ingestor, client, prefix="/leave/") == {
        "leave/one": "unchanged",
        "leave/two": "unchanged",
    }
    with Session(engine) as session:
        assert session.scalar(select(func.count()).select_from(Document)) == 3


def test_a_sync_counts_the_pages_it_removed(ingestor: Ingestor, settings: Settings) -> None:
    client, publish = site("leave", "parking", settings=settings)
    configured = settings.model_copy(update={"help_centre_sitemap_url": f"{HOST}/sitemap.xml"})
    syncer = Syncer()
    syncer.start()
    syncer.run(ingestor, client, configured)
    publish("leave", "canteen")

    syncer.start()
    syncer.run(ingestor, client, configured)

    assert syncer.job == SyncJob("done", new_pages=1, failed_pages=0, removed_pages=1)


# On a schedule


def test_the_help_centre_is_synced_on_a_schedule_one_sync_at_a_time(
    ingestor: Ingestor, settings: Settings
) -> None:
    runs: list[str] = []

    class Recording(Syncer):
        def run(self, ingestor: Ingestor, client: PoliteClient, settings: Settings) -> None:
            runs.append(self.job.state)
            self.job = SyncJob("done")

    async def scheduled(syncer: Syncer, turns: int) -> None:
        task = asyncio.create_task(sync_every(0.01, syncer, lambda: ingestor, settings))
        for _ in range(500):
            await asyncio.sleep(0.01)
            if len(runs) >= turns:
                break
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

    asyncio.run(scheduled(Recording(), 2))
    assert runs == ["running", "running"]  # each claimed its turn before running

    busy = Recording()
    busy.job = SyncJob("running")  # a sync someone started by hand
    runs.clear()
    asyncio.run(scheduled(busy, 1))
    assert runs == []
