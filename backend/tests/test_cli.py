"""The `cited` command end to end, with the fake embedder."""

import re
from collections.abc import Iterator
from pathlib import Path

import pytest
from conftest import FIXTURES, using_database
from sqlalchemy import URL, Engine

from app import corpus
from app.cli import main

LIBRARY = str(FIXTURES / "library")


@pytest.fixture
def cli(engine: Engine, database_url: URL) -> Iterator[None]:
    with using_database(database_url):
        yield


def run(*args: str) -> int:
    return main(["--embedder", "fake", *args])


def test_ingest_search_and_stats(cli: None, capsys: pytest.CaptureFixture[str]) -> None:
    assert run("ingest", LIBRARY) == 0
    assert "2 added, 0 updated, 0 unchanged, 0 failed" in capsys.readouterr().out
    assert run("ingest", LIBRARY) == 0
    assert "0 added, 0 updated, 2 unchanged, 0 failed" in capsys.readouterr().out

    assert run("search", "scanner battery will not charge", "-k", "2") == 0
    out = capsys.readouterr().out
    assert out.startswith("1. Handheld scanners, Battery will not charge\n")
    assert "| Clean the charging contacts with a dry cloth" in out
    assert "vector #1" in out and "full text #1" in out
    assert "2. " in out and "3. " not in out

    assert run("stats") == 0
    out = capsys.readouterr().out
    assert "Documents: 2" in out
    assert "by kind: html 1, markdown 1" in out
    assert "Embedded with fake-words-v1: 2 documents" in out


def test_ingest_reports_a_bad_file_and_keeps_going(
    cli: None, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "broken.pdf").write_bytes(b"not a pdf")
    (tmp_path / "fine.md").write_text("# Fine\n\nAll good.", encoding="utf-8")

    assert run("ingest", str(tmp_path)) == 1

    out = capsys.readouterr().out
    assert "1 added, 0 updated, 0 unchanged, 1 failed" in out
    assert "could not be read" in out


def test_a_manifest_supplies_address_title_and_credit(
    cli: None, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "page.html").write_text("<main><p>Gates shut at ten.</p></main>", encoding="utf-8")
    entry = 'file = "{}"\nurl = "https://example.test/{}"\nkind = "help-page"\n'
    entry += 'title = "Gate hours"\nlicence = "OGL-3.0"\nattribution = "Credit line."\n'
    (tmp_path / corpus.MANIFEST).write_text(
        "".join(f"[[document]]\n{entry.format(n, n)}" for n in ("page.html", "absent.html")),
        encoding="utf-8",
    )

    assert run("ingest", str(tmp_path)) == 1
    assert "Run: uv run cited fetch" in capsys.readouterr().out

    assert run("search", "when do the gates shut") == 0
    out = capsys.readouterr().out
    assert "1. Gate hours" in out
    assert "https://example.test/page.html" in out
    assert out.rstrip().endswith("Credit line.")


def test_nothing_to_ingest_is_an_error(cli: None, capsys: pytest.CaptureFixture[str]) -> None:
    assert run("ingest", "no-such-folder") == 2
    assert "No such file or folder" in capsys.readouterr().err


def test_the_corpus_manifest_is_sound() -> None:
    sources = corpus.read_manifest(corpus.DEFAULT_DIRECTORY)

    assert len({s.url for s in sources}) == len({s.file for s in sources}) == len(sources)
    assert sum(s.kind == "pdf" for s in sources) >= 2
    for source in sources:
        assert source.kind in ("pdf", "html", "help-page")
        assert source.licence in ("OGL-3.0", "CC-BY-SA-4.0", "CC-BY-4.0", "CC0-1.0")
        assert source.url.startswith("https://") and source.attribution


def test_a_manifest_cannot_point_outside_its_folder(tmp_path: Path) -> None:
    (tmp_path / corpus.MANIFEST).write_text(
        '[[document]]\nfile = "../escape.pdf"\nurl = "https://example.test/x"\nkind = "pdf"\n'
        'title = "x"\nlicence = "OGL-3.0"\nattribution = "x"\n',
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="outside"):
        corpus.read_manifest(tmp_path)


def test_every_corpus_file_is_pinned_by_a_hash() -> None:
    for source in corpus.read_manifest(corpus.DEFAULT_DIRECTORY):
        assert re.fullmatch(r"[0-9a-f]{64}", source.sha256), source.file
