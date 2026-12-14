"""Markdown as plain text with its headings kept.

Markup such as emphasis and link targets is dropped, so that a quote reads as a person would
type it.
"""

import re

from markdown_it import MarkdownIt
from markdown_it.token import Token

from app.loaders.base import Block, LoadedDocument, LoaderError, assemble
from app.loaders.html import blocks_from_html, parse

_FRONT_MATTER = re.compile(r"\A---[ \t]*\n(.*?)\n---[ \t]*(\n|\Z)", re.DOTALL)
# Template tags of static site generators, e.g. {{< note >}} or {{% alert %}}.
_SHORTCODE = re.compile(r"\{\{[<%].*?[%>]\}\}", re.DOTALL)


def load_markdown(data: bytes, *, source: str, fallback_title: str) -> LoadedDocument:
    content = data.decode("utf-8-sig", errors="replace").replace("\r\n", "\n")
    title = None
    if front_matter := _FRONT_MATTER.match(content):
        if found := re.search(r"^title:\s*(.+?)\s*$", front_matter[1], re.MULTILINE):
            title = found[1].strip("\"'")
        content = content[front_matter.end() :]
    content = _SHORTCODE.sub("", content)

    blocks = _blocks(MarkdownIt("commonmark").enable("table").parse(content))
    if title is None:
        title = next((b.text for b in blocks if b.heading_level == 1), fallback_title)

    text, sections = assemble(blocks, title)
    if not text:
        raise LoaderError("The file has no text.")
    return LoadedDocument(
        title=title,
        kind="markdown",
        source=source,
        text=text,
        sections=sections,
        size_bytes=len(data),
        extent_count=len(sections),
    )


def _inline_text(token: Token) -> str:
    parts: list[str] = []
    for child in token.children or []:
        if child.type in ("text", "code_inline"):
            parts.append(child.content)
        elif child.type == "softbreak":
            parts.append(" ")
        elif child.type == "hardbreak" or child.content.lower().startswith("<br"):
            parts.append("\n")
        elif child.type == "image":
            parts.append(child.content)  # the alt text
    lines = "".join(parts).split("\n")
    return "\n".join(filter(None, (" ".join(line.split()) for line in lines)))


def _blocks(tokens: list[Token]) -> list[Block]:
    blocks: list[Block] = []
    heading_level: int | None = None
    row: list[str] | None = None
    rows = 0
    marker = ""
    tight = False

    for index, token in enumerate(tokens):
        match token.type:
            case "heading_open":
                heading_level = int(token.tag[1])
            case "list_item_open":
                marker = "- "
                previous = tokens[index - 1].type if index else ""
                tight = previous == "list_item_close"
            case "table_open":
                rows = 0
            case "tr_open":
                row = []
            case "tr_close":
                if row is not None and any(row):
                    blocks.append(Block(" | ".join(row), tight=rows > 0))
                    rows += 1
                row = None
            case "inline":
                text = _inline_text(token)
                if row is not None:
                    row.append(text)
                elif text:
                    if heading_level is not None:
                        blocks.append(Block(text, heading_level=heading_level))
                        heading_level = None
                    else:
                        blocks.append(Block(marker + text, tight=tight))
                    marker, tight = "", False
            case "fence" | "code_block":
                blocks.append(Block(token.content.rstrip("\n")))
            case "html_block":
                blocks.extend(blocks_from_html(parse(token.content)))
    return blocks
