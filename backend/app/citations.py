"""Grounded or silent (rule 1): a quote counts only if it is word for word in its passage.

The one thing allowed to differ is white space. Everything else, including curly quotes and
dashes, must match, and the text returned is always the passage's own.
"""

import re
import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

Span = tuple[int, int]

_WORD = re.compile(r"\w+")
# Where a sentence or a line ends, the same places chunking cuts at.
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+|\n+")
_COMMON = (
    "a about an and any are as at be by can could do does for from get has have how i if in is "
    "it its may me my of on or our should so than that the their them there they this to was we "
    "what when where which who why will with would you your"
)
_COMMON_WORDS = frozenset(_COMMON.split())


@dataclass(frozen=True)
class DraftCitation:
    """A citation as the model offered it. `chunk_id` is None if it named no passage it was
    given."""

    chunk_id: uuid.UUID | None
    quote: str


@dataclass(frozen=True)
class DraftSentence:
    text: str
    citations: tuple[DraftCitation, ...]


@dataclass(frozen=True)
class QuoteCheck:
    chunk_id: uuid.UUID | None
    quote: str  # as offered
    verified: bool


@dataclass(frozen=True)
class VerifiedCitation:
    marker: int  # the number shown in the answer
    chunk_id: uuid.UUID
    quote: str  # exactly as it stands in the passage
    start: int  # offsets in the passage, in characters
    end: int


@dataclass(frozen=True)
class CheckedSentence:
    text: str
    markers: tuple[int, ...]


@dataclass(frozen=True)
class CheckedAnswer:
    sentences: tuple[CheckedSentence, ...]  # empty when nothing survived
    citations: tuple[VerifiedCitation, ...]
    quotes: tuple[QuoteCheck, ...]  # every quote the model offered, kept or not


def find_quote(quote: str, text: str, *, min_words: int = 1) -> Span | None:
    """Where `quote` stands in `text`, allowing only white space to differ.

    A quote must start and end on a whole word and a whole number, so that "9 hours" is not
    found inside "19 hours", nor "up to 1" inside "up to 1,000".
    """
    words = quote.split()
    if len(words) < min_words:
        return None
    pattern = r"\s+".join(map(re.escape, words))
    # A look-ahead, so that overlapping places are all tried.
    for match in re.finditer(f"(?=({pattern}))", text):
        start, end = match.span(1)
        if not _splits_a_word(text, start) and not _splits_a_word(text, end):
            return start, end
    return None


def _splits_a_word(text: str, at: int) -> bool:
    """Whether cutting `text` at this point would cut a word or a number in two.

    Hyphenated words count as one word, and figures such as 1,000, 4.5 or 10–20 as one number.
    """
    if not 0 < at < len(text):
        return False
    before, after = text[at - 1], text[at]
    if before.isalnum() and after.isalnum():
        return True
    # The cut may fall just before or just after the mark that joins the two halves.
    for left, joiner, right in (
        (before, after, text[at + 1 : at + 2]),
        (text[at - 2 : at - 1], before, after),
    ):
        if joiner in "-‐‑" and left.isalnum() and right.isalnum():
            return True
        if joiner in ".,–" and left.isdigit() and right.isdigit():
            return True
    return False


def check_sentences(
    sentences: Sequence[DraftSentence],
    passages: Mapping[uuid.UUID, str],
    *,
    min_words: int,
) -> CheckedAnswer:
    """Keep the quotes that are really in their passages, and the sentences that keep one.

    Citations are numbered in the order the answer first uses them, and the same passage text
    cited twice keeps one number.
    """
    markers: dict[tuple[uuid.UUID, int, int], VerifiedCitation] = {}
    kept: list[CheckedSentence] = []
    checks: list[QuoteCheck] = []

    for sentence in sentences:
        found: list[tuple[uuid.UUID, Span]] = []
        for citation in sentence.citations:
            text = passages.get(citation.chunk_id) if citation.chunk_id else None
            span = None if text is None else find_quote(citation.quote, text, min_words=min_words)
            checks.append(QuoteCheck(citation.chunk_id, citation.quote, span is not None))
            if span is not None:
                found.append((citation.chunk_id, span))
        if not found or not sentence.text.strip():
            continue

        numbers: list[int] = []
        for chunk_id, (start, end) in found:
            key = (chunk_id, start, end)
            if key not in markers:
                quote = passages[chunk_id][start:end]
                markers[key] = VerifiedCitation(len(markers) + 1, chunk_id, quote, start, end)
            if markers[key].marker not in numbers:
                numbers.append(markers[key].marker)
        kept.append(CheckedSentence(sentence.text.strip(), tuple(numbers)))

    return CheckedAnswer(tuple(kept), tuple(markers.values()), tuple(checks))


def content_words(text: str) -> set[str]:
    """The words that say what a text is about, roughly singular."""
    words = (w for w in _WORD.findall(text.lower()) if w not in _COMMON_WORDS)
    return {w.removesuffix("s") if len(w) > 3 else w for w in words}


def sentence_spans(text: str) -> list[Span]:
    spans: list[Span] = []
    position = 0
    for match in _SENTENCE_END.finditer(text):
        spans.append((position, match.start()))
        position = match.end()
    spans.append((position, len(text)))
    stripped = []
    for start, end in spans:
        piece = text[start:end]
        start += len(piece) - len(piece.lstrip())
        end -= len(piece) - len(piece.rstrip())
        if start < end:
            stripped.append((start, end))
    return stripped


def best_sentence(question: str, text: str, *, limit: int = 300) -> tuple[Span, int]:
    """The sentence of a passage that shares most words with the question, and how many.

    Used to pick what to show from a passage. The span is a verbatim slice, cut between words
    if the sentence is very long.
    """
    wanted = content_words(question)
    spans = sentence_spans(text) or [(0, len(text))]
    # Lines of a word or two are headings and labels, so prefer anything longer.
    full = [s for s in spans if len(text[s[0] : s[1]].split()) >= 4] or spans
    start, end = max(full, key=lambda s: len(wanted & content_words(text[s[0] : s[1]])))
    if end - start > limit:
        cut = text.rfind(" ", start + 1, start + limit)
        end = cut if cut > start else start + limit
    return (start, end), len(wanted & content_words(text[start:end]))


def utf16_offset(text: str, index: int) -> int:
    """A Python character offset as a browser counts it, where some characters take two."""
    return len(text[:index].encode("utf-16-le")) // 2
