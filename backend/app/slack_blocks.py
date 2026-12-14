"""What the bot says on Slack, as Block Kit: an answer, "I don't know", or a plain error.

Words from documents, from the model and from the person asking go into plain-text elements,
which Slack does not interpret, so nothing in a document can ping a channel or pose as a link.
Quotes are rich-text quotes for the same reason. Only the fallback `text`, which Slack shows in
notifications, is read as markup, so it is escaped.
"""

import textwrap
import uuid
from collections.abc import Sequence
from typing import Any

from app.schemas import Answer, Passage, Refusal
from app.search import Hit

SEARCHING = "Searching the documents"
HEADLINE = "I don't know."
NOT_COVERED = "The documents do not cover this."
CLOSEST = "None of these answers the question."

SECTION_LIMIT = 3000  # Slack's limit for the text of one section
QUOTE_LIMIT = 300  # a source is a short quote: the rest is a click away
SOURCE_LIMIT = 20  # well inside Slack's limit of blocks in one message

Block = dict[str, Any]
Message = dict[str, Any]  # the `text` and `blocks` of one Slack message


def notice(text: str) -> Message:
    """One plain line: the placeholder, an error or a hint."""
    return {"text": _escape(text), "blocks": [_plain(text)]}


def answer_message(answer: Answer, hits: Sequence[Hit], base_url: str | None) -> Message:
    """The answer with its numbered markers, then each source it quotes."""
    body = " ".join(
        f"{sentence.text} {''.join(f'[{marker}]' for marker in sentence.markers)}"
        for sentence in answer.sentences
    )
    parts = textwrap.wrap(body, SECTION_LIMIT, break_on_hyphens=False)
    blocks = [_plain(part) for part in parts]
    blocks.append({"type": "divider"})
    shown = answer.citations[:SOURCE_LIMIT]
    blocks += [_source(f"[{c.marker}]", c, base_url) for c in shown]
    if left := len(answer.citations) - len(shown):
        blocks.append(_context(f"{left} more sources are not shown here."))
    blocks += _credits(shown, hits)
    return {"text": _escape(parts[0]), "blocks": blocks}


def unknown_message(refusal: Refusal, hits: Sequence[Hit], base_url: str | None) -> Message:
    """ "I don't know" is an answer in its own right: why, and the passages that came closest."""
    blocks = [_markup(f"*{HEADLINE}* {NOT_COVERED}"), _plain(refusal.reason)]
    if refusal.closest:
        blocks.append(_markup(f"*Closest passages.* {CLOSEST}"))
        blocks += [
            _source(f"{number}.", passage, base_url)
            for number, passage in enumerate(refusal.closest, start=1)
        ]
        blocks += _credits(refusal.closest, hits)
    return {"text": _escape(f"{HEADLINE} {NOT_COVERED}"), "blocks": blocks}


def passage_url(base_url: str, chunk_id: uuid.UUID) -> str:
    """Where the web page shows a passage in its context."""
    return f"{base_url.rstrip('/')}/?passage={chunk_id}"


def _source(label: str, passage: Passage, base_url: str | None) -> Block:
    place = f"page {passage.page}" if passage.page is not None else passage.heading
    line: list[Block] = [
        {"type": "text", "text": f"{label} "},
        {"type": "text", "text": passage.document_title, "style": {"bold": True}},
    ]
    if place:
        line.append({"type": "text", "text": f", {place}"})
    if base_url:
        line.append({"type": "text", "text": "  "})
        url = passage_url(base_url, passage.chunk_id)
        line.append({"type": "link", "url": url, "text": "Open passage"})
    return {
        "type": "rich_text",
        "elements": [
            {"type": "rich_text_section", "elements": line},
            {
                "type": "rich_text_quote",
                "elements": [{"type": "text", "text": _shortened(passage.quote)}],
            },
        ],
    }


def _shortened(quote: str) -> str:
    """On one line and no longer than `QUOTE_LIMIT`, cut between words."""
    text = " ".join(quote.split())
    if len(text) <= QUOTE_LIMIT:
        return text
    cut = text.rfind(" ", 0, QUOTE_LIMIT)
    return text[: cut if cut > 0 else QUOTE_LIMIT] + "…"


def _credits(passages: Sequence[Passage], hits: Sequence[Hit]) -> list[Block]:
    """The credit lines the sample documents' licences ask for, as `cited ask` prints them."""
    quoted = {passage.chunk_id for passage in passages}
    lines = dict.fromkeys(
        hit.attribution for hit in hits if hit.chunk_id in quoted and hit.attribution
    )
    return [_context("\n".join(lines))] if lines else []


def _plain(text: str) -> Block:
    return {"type": "section", "text": _plain_text(text[:SECTION_LIMIT])}


def _markup(text: str) -> Block:
    """For our own fixed wording only."""
    return {"type": "section", "text": {"type": "mrkdwn", "text": text}}


def _context(text: str) -> Block:
    return {"type": "context", "elements": [_plain_text(text[:SECTION_LIMIT])]}


def _plain_text(text: str) -> Block:
    return {"type": "plain_text", "text": text, "emoji": False}


def _escape(text: str) -> str:
    """The three characters Slack reads as the start of a mention, a link or an entity."""
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
