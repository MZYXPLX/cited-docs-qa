"""Fetching the sample corpus: what is saved, and how the hashes are checked.

A local fixture file plays the publisher's page, so nothing touches the network.
"""

import hashlib
from pathlib import Path

import httpx
import pytest
from conftest import FIXTURES

from app import cli, corpus
from app.config import Settings
from app.crawl import PoliteClient

PAGE = (FIXTURES / "library" / "scanner-help.html").read_bytes()
URL = "https://example.test/scanners"
ENTRY = f"""# A comment that must survive.

[[document]]
file = "files/scanners.html"
url = "{URL}"
kind = "help-page"
title = "Scanners"
licence = "OGL-3.0"
attribution = "Credit."
"""


class Publisher:
    def __init__(self, folder: Path, settings: Settings) -> None:
        self.folder = folder
        self.saved = folder / "files" / "scanners.html"
        self.page = PAGE
        self.requests = 0
        self.settings = settings
        (folder / corpus.MANIFEST).write_text(ENTRY, encoding="utf-8")

    def client(self, *_: object) -> PoliteClient:
        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/robots.txt":
                return httpx.Response(404)
            self.requests += 1
            headers = {"content-type": "text/html"}
            return httpx.Response(200, content=self.page, headers=headers)

        transport = httpx.MockTransport(handler)
        return PoliteClient(
            self.settings, client=httpx.Client(transport=transport), sleep=lambda _: None
        )

    def fetch(self, *, accept_changes: bool = False) -> str:
        [result] = corpus.fetch(self.folder, self.client(), accept_changes=accept_changes)
        return result.status

    @property
    def recorded(self) -> str:
        return corpus.read_manifest(self.folder)[0].sha256

    def change(self) -> None:
        self.page = PAGE.replace(b"three seconds", b"five seconds")


@pytest.fixture
def publisher(tmp_path: Path, settings: Settings) -> Publisher:
    return Publisher(tmp_path, settings)


def test_keeps_only_the_article_of_a_web_page(publisher: Publisher) -> None:
    publisher.fetch(accept_changes=True)

    saved = publisher.saved.read_text(encoding="utf-8")
    assert f"Source: {URL}" in saved
    assert "Hold the printer button" in saved
    for gone in ("window.tracking", "Home", "Copyright notice", "id=", "<script"):
        assert gone not in saved


def test_accepting_records_the_hash_of_the_saved_file(publisher: Publisher) -> None:
    assert publisher.fetch(accept_changes=True) == "accepted"

    assert publisher.recorded == hashlib.sha256(publisher.saved.read_bytes()).hexdigest()
    manifest = (publisher.folder / corpus.MANIFEST).read_text(encoding="utf-8")
    assert manifest.startswith("# A comment that must survive.")
    assert manifest.count("sha256 = ") == 1


def test_a_file_that_matches_is_not_downloaded_again(publisher: Publisher) -> None:
    publisher.fetch(accept_changes=True)

    assert publisher.fetch() == "present"
    assert publisher.requests == 1

    publisher.saved.unlink()
    assert publisher.fetch() == "fetched"
    assert publisher.requests == 2


def test_a_source_without_a_hash_is_not_saved(publisher: Publisher) -> None:
    assert publisher.fetch() == "changed"
    assert not publisher.saved.exists()


def test_a_changed_source_is_not_saved_unless_accepted(publisher: Publisher) -> None:
    publisher.fetch(accept_changes=True)
    pinned = publisher.recorded
    publisher.saved.unlink()
    publisher.change()

    assert publisher.fetch() == "changed"
    assert not publisher.saved.exists()
    assert publisher.recorded == pinned

    assert publisher.fetch(accept_changes=True) == "accepted"
    assert "five seconds" in publisher.saved.read_text(encoding="utf-8")
    assert publisher.recorded != pinned
    assert publisher.fetch() == "present"


def test_the_command_fails_and_names_what_changed(
    publisher: Publisher, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(cli, "PoliteClient", publisher.client)
    folder = ["--dir", str(publisher.folder)]
    assert cli.main(["fetch", *folder, "--accept-changes"]) == 0
    publisher.saved.unlink()
    publisher.change()
    capsys.readouterr()

    assert cli.main(["fetch", *folder]) == 1
    out = capsys.readouterr().out
    assert f"Changed upstream since their hashes were recorded:\n  {URL}\n" in out
    assert "--accept-changes" in out

    assert cli.main(["fetch", *folder, "--accept-changes"]) == 0
