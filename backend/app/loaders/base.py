"""What every loader produces: one extracted text, and the sections it is made of.

Chunks are slices of that text, so a quote can always be checked against it word for word.
"""

import hashlib
import json
from collections.abc import Sequence
from dataclasses import dataclass


class LoaderError(Exception):
    """A document could not be read. The message is shown to the person who added it."""


@dataclass(frozen=True)
class Section:
    """A span of the text that chunking never crosses: a page, or the text under one heading."""

    start: int
    end: int
    page: int | None = None
    heading_path: str | None = None


@dataclass(frozen=True)
class LoadedDocument:
    title: str
    kind: str  # pdf, markdown, html or help-page
    source: str  # file path or page address; identifies the document
    text: str
    sections: tuple[Section, ...]
    size_bytes: int
    extent_count: int  # pages for a PDF, sections for everything else
    url: str | None = None
    attribution: str | None = None

    @property
    def content_hash(self) -> str:
        """Changes when anything that is indexed or shown changes."""
        sections = [(s.start, s.end, s.page, s.heading_path) for s in self.sections]
        payload = [self.title, self.kind, self.url, self.attribution, self.text, sections]
        return hashlib.sha256(json.dumps(payload).encode()).hexdigest()


@dataclass(frozen=True)
class Block:
    """A heading, paragraph, list item or table row from a marked-up document."""

    text: str
    heading_level: int | None = None
    # Follows the previous block on the next line, as list items and table rows do.
    tight: bool = False


def assemble(blocks: Sequence[Block], title: str) -> tuple[str, tuple[Section, ...]]:
    """Join blocks into the document text and record which heading each part falls under.

    A heading with nothing under it shares a section with the heading that follows, and one at
    the very end gets no section: on its own there is nothing to find or quote.
    """
    parts: list[str] = []
    length = 0
    starts: list[tuple[int, str | None]] = []
    headings: list[tuple[int, str]] = []
    has_body = False  # whether the latest section holds anything besides headings

    for block in blocks:
        if not block.text.strip():
            continue
        if parts:
            separator = "\n" if block.tight else "\n\n"
            parts.append(separator)
            length += len(separator)

        if block.heading_level is not None:
            headings = [(level, name) for level, name in headings if level < block.heading_level]
            headings.append((block.heading_level, block.text))
            # A top heading that only repeats the title adds nothing to a citation.
            shown = [
                name
                for level, name in headings
                if not (level == 1 and name.casefold() == title.casefold())
            ]
            path = " > ".join(shown) or None
            if starts and not has_body:
                starts[-1] = (starts[-1][0], path)
            else:
                starts.append((length, path))
            has_body = False
        else:
            if not starts:
                starts.append((length, None))
            has_body = True

        parts.append(block.text)
        length += len(block.text)

    text = "".join(parts)
    ends = [start for start, _ in starts[1:]] + [len(text)]
    sections = [
        Section(start=start, end=start + len(text[start:end].rstrip()), heading_path=path)
        for (start, path), end in zip(starts, ends, strict=True)
    ]
    if len(sections) > 1 and not has_body:
        sections.pop()
    return text, tuple(sections)
