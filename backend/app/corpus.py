"""The sample corpus: a manifest (`sources.toml`) of freely licensed documents, and fetching them.

The documents are not kept in the repository. The manifest pins each one by the sha256 of the
saved file, and gives ingest its public address, title and credit line.
"""

import hashlib
import html
import re
import tomllib
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from app.crawl import CrawlError, PoliteClient
from app.loaders.html import main_content, page_title, parse

MANIFEST = "sources.toml"
DEFAULT_DIRECTORY = Path(__file__).resolve().parents[2] / "evals" / "corpus"

# For the demo (`cited seed-demo`): documents that only some groups may read, by address, so that
# access by group can be seen. A person outside them gets "I don't know" for what only these say.
DEMO_GROUPS: dict[str, tuple[str, ...]] = {
    "https://www.gov.uk/drivers-hours/gb-domestic-rules": ("drivers",),
    "https://www.gov.uk/drivers-hours/eu-rules": ("drivers",),
}


@dataclass(frozen=True)
class Source:
    file: str  # relative to the manifest
    url: str
    kind: str
    title: str
    licence: str
    attribution: str
    sha256: str = ""  # of the saved file; empty until first accepted


def read_manifest(directory: Path) -> list[Source]:
    with (directory / MANIFEST).open("rb") as handle:
        manifest = tomllib.load(handle)
    sources = [Source(**entry) for entry in manifest["document"]]
    for source in sources:
        if not (directory / source.file).resolve().is_relative_to(directory.resolve()):
            raise ValueError(f"{MANIFEST}: {source.file} is outside the corpus folder.")
    return sources


@dataclass(frozen=True)
class FetchResult:
    source: Source
    # present: already here and matching. changed: no longer matches, so not saved.
    # accepted: no longer matched, saved anyway and the new hash recorded.
    status: Literal["present", "fetched", "changed", "accepted", "failed"]
    size_bytes: int = 0
    error: str | None = None


def fetch(
    directory: Path, client: PoliteClient, *, accept_changes: bool = False
) -> Iterator[FetchResult]:
    """Download what is missing and check it against the manifest's hashes.

    A download that does not match is not saved unless `accept_changes` is set, which also
    records its hash. One failure does not stop the rest.
    """
    for source in read_manifest(directory):
        path = directory / source.file
        if path.is_file() and _digest(path.read_bytes()) == source.sha256:
            yield FetchResult(source, "present", path.stat().st_size)
            continue
        try:
            content = client.get(source.url).content
            if source.kind != "pdf":
                content = _reduce_page(content, source)
        except CrawlError as error:
            yield FetchResult(source, "failed", error=str(error))
            continue

        digest = _digest(content)
        matches = digest == source.sha256
        if not matches and not accept_changes:
            yield FetchResult(source, "changed")
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        if not matches:
            _record_hash(directory, source.file, digest)
        yield FetchResult(source, "fetched" if matches else "accepted", len(content))


def _digest(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def _record_hash(directory: Path, file: str, digest: str) -> None:
    """Set one entry's sha256, leaving the rest of the manifest, comments included, as it is."""
    manifest = directory / MANIFEST
    blocks = re.split(r"(?m)^(?=\[\[document\]\])", manifest.read_text(encoding="utf-8"))
    line = f'sha256 = "{digest}"'
    for index, block in enumerate(blocks):
        file_line = re.search(rf'(?m)^file = "{re.escape(file)}"$', block)
        if file_line is None:
            continue
        block, found = re.subn(r'(?m)^sha256 = ".*"$', line, block)
        if not found:
            block = f"{block[: file_line.end()]}\n{line}{block[file_line.end() :]}"
        blocks[index] = block
        manifest.write_text("".join(blocks), encoding="utf-8", newline="\n")
        return
    raise ValueError(f'{MANIFEST}: no line reading file = "{file}" to record a hash under.')


def _reduce_page(content: bytes, source: Source) -> bytes:
    """Keep the article only: no scripts, navigation or styling from the publisher's site."""
    soup = parse(content)
    title = page_title(soup) or source.title
    main = main_content(soup)
    for image in main.find_all("img"):
        image.extract()
    for element in main.find_all(True):
        element.attrs = {}
    return (
        "<!doctype html>\n"
        f"<!-- Source: {source.url}\n"
        f"     Licence: {source.licence}. {source.attribution}\n"
        "     Reduced to the main content of the page. -->\n"
        '<html lang="en">\n'
        f'<head><meta charset="utf-8"><title>{html.escape(title)}</title></head>\n'
        f"<body><main>{main.decode_contents().strip()}</main></body>\n"
        "</html>\n"
    ).encode()
