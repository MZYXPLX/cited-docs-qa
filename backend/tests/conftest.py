"""Database tests run against their own database, created next to the one in DATABASE_URL, so
that they never touch ingested documents.
"""

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import URL, Engine, create_engine, make_url, text

from app.access import Reader
from app.config import Settings, get_settings
from app.db import get_engine

BACKEND = Path(__file__).resolve().parents[1]
FIXTURES = BACKEND / "tests" / "fixtures"

# The seeded service person (migration 0005): reads every document that has a group.
SERVICE = Reader(
    "eval", "Evaluation and command line", ("everyone", "drivers", "managers", "people", "it")
)


@contextmanager
def using_database(url: URL) -> Iterator[None]:
    """Point the application, and Alembic with it, at another database."""
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("DATABASE_URL", url.render_as_string(hide_password=False))
        get_settings.cache_clear()
        get_engine.cache_clear()
        try:
            yield
        finally:
            get_settings.cache_clear()
            get_engine.cache_clear()


def migrate(url: URL, revision: str) -> None:
    config = Config(BACKEND / "alembic.ini")
    with using_database(url):
        if revision == "base":
            command.downgrade(config, revision)
        else:
            command.upgrade(config, revision)


@pytest.fixture(scope="session")
def make_database() -> Iterator[Callable[[str], URL]]:
    """Create empty databases, dropped again at the end of the run."""
    server = create_engine(get_settings().database_url, isolation_level="AUTOCOMMIT")
    created: list[str] = []

    def make(name: str) -> URL:
        with server.connect() as connection:
            connection.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
            connection.execute(text(f'CREATE DATABASE "{name}"'))
        created.append(name)
        return make_url(get_settings().database_url).set(database=name)

    yield make
    with server.connect() as connection:
        for name in created:
            connection.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
    server.dispose()


@pytest.fixture(scope="session")
def database_url(make_database: Callable[[str], URL]) -> URL:
    url = make_database("cited_test")
    migrate(url, "head")
    return url


@pytest.fixture(scope="session")
def shared_engine(database_url: URL) -> Iterator[Engine]:
    engine = create_engine(database_url)
    yield engine
    engine.dispose()


@pytest.fixture
def engine(shared_engine: Engine) -> Engine:
    """The test database, emptied of all but the seeded people and groups, as they were."""
    with shared_engine.begin() as connection:
        connection.execute(text("TRUNCATE documents, traces, answer_settings CASCADE"))
        connection.execute(text("UPDATE people SET slack_user_id = NULL"))
    return shared_engine


@pytest.fixture
def settings() -> Settings:
    return Settings(
        _env_file=None,
        database_url=get_settings().database_url,
        embedder="fake",
        embedding_dim=get_settings().embedding_dim,  # the size the column was created with
        chunk_target_tokens=400,
        chunk_max_tokens=500,
        chunk_overlap_tokens=50,
        crawler_delay_seconds=1.0,
    )


def make_pdf(pages: list[list[str]]) -> bytes:
    """A small but valid PDF with one line of Helvetica per string."""

    def escape(line: str) -> str:
        return line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    page_ids = [4 + 2 * index for index in range(len(pages))]
    kids = " ".join(f"{number} 0 R" for number in page_ids)
    objects = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        f"<< /Type /Pages /Kids [{kids}] /Count {len(pages)} >>",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    for page_id, lines in zip(page_ids, pages, strict=True):
        shown = " ".join(f"({escape(line)}) Tj T*" for line in lines)
        stream = f"BT /F1 12 Tf 16 TL 72 760 Td {shown} ET"
        objects.append(
            "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 3 0 R >> >> /Contents {page_id + 1} 0 R >>"
        )
        objects.append(f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream")

    output = bytearray(b"%PDF-1.4\n")
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(output))
        output += f"{number} 0 obj\n{body}\nendobj\n".encode("latin-1")
    xref = len(output)
    output += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    output += "".join(f"{offset:010} 00000 n \n" for offset in offsets).encode()
    output += (
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n"
    ).encode()
    return bytes(output)
