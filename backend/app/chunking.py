"""Split a document into passages: on pages and headings first, then by size.

Every passage is a `(start, end)` span of the document text, so its text is verbatim by
construction.
"""

import math
import re
from dataclasses import dataclass

from app.loaders.base import LoadedDocument

# Bump when a change here should re-index documents that have not changed themselves.
CHUNKER_VERSION = "1"

Span = tuple[int, int]

_CHARS_PER_TOKEN = 4
# Where a passage may be cut: after a sentence, or at the end of a line.
_BREAK = re.compile(r"(?<=[.!?])\s+|\n+")


@dataclass(frozen=True)
class ChunkSpan:
    start: int
    end: int
    page: int | None
    heading_path: str | None
    token_count: int


def estimate_tokens(text: str) -> int:
    """About four characters to a token in English. Close enough to size passages."""
    return math.ceil(len(text) / _CHARS_PER_TOKEN)


def chunk_document(
    document: LoadedDocument, *, target_tokens: int, max_tokens: int, overlap_tokens: int
) -> list[ChunkSpan]:
    text = document.text
    chunks: list[ChunkSpan] = []
    for section in document.sections:
        for start, end in _split(
            text, (section.start, section.end), target_tokens, max_tokens, overlap_tokens
        ):
            chunks.append(
                ChunkSpan(
                    start=start,
                    end=end,
                    page=section.page,
                    heading_path=section.heading_path,
                    token_count=estimate_tokens(text[start:end]),
                )
            )
    return chunks


def _split(text: str, span: Span, target: int, maximum: int, overlap: int) -> list[Span]:
    start, end = _strip(text, span)
    if start >= end:
        return []
    if estimate_tokens(text[start:end]) <= maximum:
        return [(start, end)]

    def size(first: int, last: int) -> int:
        return estimate_tokens(text[first:last])

    spans: list[Span] = []
    current: list[Span] = []
    for unit in _units(text, (start, end), target):
        if current and size(current[0][0], unit[1]) > target:
            spans.append((current[0][0], current[-1][1]))
            # Repeat the last sentences, so a point that straddles the cut is whole somewhere.
            tail = len(current)
            while tail > 1 and size(current[tail - 1][0], current[-1][1]) <= overlap:
                tail -= 1
            current = current[tail:]
            if current and size(current[0][0], unit[1]) > maximum:
                current = []
        current.append(unit)
    spans.append((current[0][0], current[-1][1]))

    # Fold a short tail into the passage before it, if the two fit together.
    if len(spans) > 1 and size(*spans[-1]) < target // 4 and size(spans[-2][0], end) <= maximum:
        spans[-2:] = [(spans[-2][0], end)]
    return spans


def _units(text: str, span: Span, target: int) -> list[Span]:
    """Sentences and lines; anything longer than a passage is cut between words."""
    start, end = span
    pieces: list[Span] = []
    position = start
    for match in _BREAK.finditer(text, start, end):
        pieces.append((position, match.start()))
        position = match.end()
    pieces.append((position, end))

    units: list[Span] = []
    limit = target * _CHARS_PER_TOKEN
    for first, last in pieces:
        while last - first > limit:
            cut = text.rfind(" ", first + 1, first + limit)
            if cut == -1:
                cut = first + limit
            units.append(_strip(text, (first, cut)))
            first = _strip(text, (cut, last))[0]
        units.append((first, last))
    return [(first, last) for first, last in units if first < last]


def _strip(text: str, span: Span) -> Span:
    start, end = span
    while start < end and text[start].isspace():
        start += 1
    while end > start and text[end - 1].isspace():
        end -= 1
    return start, end
