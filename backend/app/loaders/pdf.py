"""PDF text with page numbers, using pypdf (BSD licence)."""

import re
from collections import Counter
from io import BytesIO

from pypdf import PdfReader
from pypdf.errors import PyPdfError

from app.loaders.base import LoadedDocument, LoaderError, Section

_REPLACEMENTS = {
    " ": " ",  # no-break space
    "­": "",  # soft hyphen
    "�": "",  # characters the PDF does not map to text
    "\x00": "",
    "ﬀ": "ff",
    "ﬁ": "fi",
    "ﬂ": "fl",
    "ﬃ": "ffi",
    "ﬄ": "ffl",
}
# How many lines at the top and bottom of a page can be a running header or footer.
_EDGE_LINES = 4
_BULLETS = "■▪•●◦‣"


def load_pdf(data: bytes, *, source: str, fallback_title: str) -> LoadedDocument:
    try:
        reader = PdfReader(BytesIO(data))
        raw_pages = [page.extract_text() or "" for page in reader.pages]
        metadata_title = (reader.metadata.title if reader.metadata else None) or ""
    except (PyPdfError, ValueError, KeyError, OSError) as error:
        raise LoaderError("The PDF could not be read; it may be damaged or locked.") from error

    pages = [_clean_lines(page) for page in raw_pages]
    _drop_running_lines(pages)

    parts: list[str] = []
    sections: list[Section] = []
    length = 0
    for number, lines in enumerate(pages, start=1):
        text = _join_wrapped(lines)
        if not text:
            continue
        if parts:
            parts.append("\n\n")
            length += 2
        sections.append(Section(start=length, end=length + len(text), page=number))
        parts.append(text)
        length += len(text)

    if not parts:
        raise LoaderError("No text found in this PDF; it may be a scan of paper pages.")

    # Metadata titles are often file names such as "indg143"; a real title has spaces.
    title = metadata_title.strip()
    if " " not in title:
        title = fallback_title

    return LoadedDocument(
        title=title,
        kind="pdf",
        source=source,
        text="".join(parts),
        sections=tuple(sections),
        size_bytes=len(data),
        extent_count=len(pages),
    )


def _clean_lines(page: str) -> list[str]:
    for old, new in _REPLACEMENTS.items():
        page = page.replace(old, new)
    lines = []
    for line in page.splitlines():
        line = re.sub(r"[ \t]+", " ", line).strip()
        # Tables often extract their bullet column on lines of its own: drop those, and write
        # the other bullets as list items.
        if line and not line.strip(_BULLETS + " "):
            continue
        lines.append(re.sub(rf"^[{_BULLETS}]\s*", "- ", line))
    return lines


def _drop_running_lines(pages: list[list[str]]) -> None:
    """Remove headers and footers: edge lines found on most pages, page numbers aside."""
    if len(pages) < 3:
        return

    def key(line: str) -> str:
        return re.sub(r"\d+", "#", line)

    def edges(lines: list[str]) -> list[int]:
        filled = [index for index, line in enumerate(lines) if line]
        return filled[:_EDGE_LINES] + filled[-_EDGE_LINES:]

    seen = Counter(k for lines in pages for k in {key(lines[i]) for i in edges(lines)})
    running = {k for k, count in seen.items() if count >= max(3, len(pages) * 0.6)}
    for lines in pages:
        for index in edges(lines):
            if key(lines[index]) in running:
                lines[index] = ""


def _join_wrapped(lines: list[str]) -> str:
    """Rejoin sentences that the page layout broke, so that quotes read as written."""
    text = ""
    blank = False
    for line in lines:
        if not line:
            blank = True
            continue
        if not text:
            text = line
        elif line[0].islower() and text[-1] not in ".:;!?":
            text += line if text.endswith("-") else f" {line}"
        else:
            text += ("\n\n" if blank else "\n") + line
        blank = False
    return text
