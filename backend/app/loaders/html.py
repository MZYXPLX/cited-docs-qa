"""The main content of an HTML page, with its headings kept."""

import re

from bs4 import BeautifulSoup, NavigableString, Tag
from bs4.element import PreformattedString

from app.loaders.base import Block, LoadedDocument, LoaderError, assemble

# Where pages usually put their own content, best first.
_MAIN_SELECTORS = ("main", "[role=main]", "article", "#content")
_NOISE_SELECTORS = (
    "script, style, noscript, template, svg, iframe, form, button, input, select, "
    "nav, aside, dialog, [hidden], [aria-hidden=true], [role=navigation], [role=search], "
    "[role=complementary], "
    # Page furniture: skip and print links, GOV.UK's related links, GitLab's feedback buttons.
    ".skip-link, .govuk-skip-link, a[href$='/print'], .gem-c-contextual-sidebar, .feedback-form"
)
_HEADINGS = {"h1", "h2", "h3", "h4", "h5", "h6"}
_BLOCK_TAGS = {
    "address",
    "article",
    "blockquote",
    "body",
    "caption",
    "dd",
    "details",
    "div",
    "dl",
    "dt",
    "figcaption",
    "figure",
    "footer",
    "header",
    "hr",
    "html",
    "main",
    "ol",
    "p",
    "section",
    "summary",
    "table",
    "tbody",
    "tfoot",
    "thead",
    "ul",
}
_LINE_BREAK = "\x00"


def parse(html: str | bytes) -> BeautifulSoup:
    # One kind of line ending, so that a checkout on Windows reads the same as one on Linux.
    html = html.replace(b"\r\n", b"\n") if isinstance(html, bytes) else html.replace("\r\n", "\n")
    return BeautifulSoup(html, "html.parser")


def main_content(soup: BeautifulSoup) -> Tag:
    """Find the content element and strip navigation and other furniture from it."""
    root: Tag = soup
    for selector in _MAIN_SELECTORS:
        found = soup.select_one(selector)
        if found is not None and found.get_text(strip=True):
            root = found
            break
    else:
        root = soup.body or soup

    for node in root.select(_NOISE_SELECTORS):
        node.extract()
    for node in root.select("header, footer"):
        if node.find("h1") is None:
            node.extract()
    return root


def page_title(soup: BeautifulSoup) -> str | None:
    heading = soup.find("h1")
    if heading is not None and (title := _heading_text(heading)):
        return title
    meta = soup.find("meta", property="og:title")
    if meta is not None and (title := str(meta.get("content", "")).strip()):
        return title
    if soup.title is not None and (title := _collapse(soup.title.get_text())):
        return title
    return None


def blocks_from_html(root: Tag) -> list[Block]:
    walker = _Walker()
    walker.walk(root)
    walker.flush()
    return walker.blocks


def load_html(data: bytes, *, source: str, fallback_title: str) -> LoadedDocument:
    soup = parse(data)
    title = page_title(soup) or fallback_title  # before main_content removes anything
    text, sections = assemble(blocks_from_html(main_content(soup)), title)
    if not text:
        raise LoaderError("No readable text found on this page.")
    return LoadedDocument(
        title=title,
        kind="html",
        source=source,
        text=text,
        sections=sections,
        size_bytes=len(data),
        extent_count=len(sections),
    )


def _collapse(text: str) -> str:
    return " ".join(text.split())


def _heading_text(heading: Tag) -> str:
    # Documentation sites add a "#" or pilcrow link after each heading.
    return re.sub(r"\s*[#¶]+$", "", _collapse(heading.get_text()))


class _Walker:
    def __init__(self) -> None:
        self.blocks: list[Block] = []
        self._inline: list[str] = []
        self._marker = ""
        self._tight = False

    def walk(self, node: Tag) -> None:
        for child in node.children:
            if isinstance(child, PreformattedString):  # comments, doctypes and the like
                continue
            if isinstance(child, NavigableString):
                self._inline.append(str(child))
            elif isinstance(child, Tag):
                self._tag(child)

    def _tag(self, tag: Tag) -> None:
        name = tag.name
        if name in _HEADINGS:
            self.flush()
            self.blocks.append(Block(_heading_text(tag), heading_level=int(name[1])))
        elif name == "pre":
            self.flush()
            self.blocks.append(Block(tag.get_text().strip("\n")))
        elif name == "tr":
            self.flush()
            cells = [
                _collapse(c.get_text(" ")) for c in tag.find_all(["td", "th"], recursive=False)
            ]
            if any(cells):
                after_row = tag.find_previous_sibling("tr") is not None
                self.blocks.append(Block(" | ".join(cells), tight=after_row))
        elif name == "li":
            self.flush()
            self._marker = "- "
            self._tight = tag.find_previous_sibling("li") is not None
            self.walk(tag)
            self.flush()
            self._marker, self._tight = "", False
        elif name == "br":
            self._inline.append(_LINE_BREAK)
        elif name in _BLOCK_TAGS:
            self.flush()
            self.walk(tag)
            self.flush()
        else:
            self.walk(tag)

    def flush(self) -> None:
        lines = "".join(self._inline).split(_LINE_BREAK)
        self._inline = []
        text = "\n".join(filter(None, (_collapse(line) for line in lines)))
        if not text:
            return
        self.blocks.append(Block(self._marker + text, tight=self._tight))
        self._marker, self._tight = "", False
