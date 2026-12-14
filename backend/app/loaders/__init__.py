"""Read files into documents, by their extension."""

from pathlib import PurePath

from app.loaders.base import LoadedDocument, LoaderError, Section
from app.loaders.html import load_html
from app.loaders.markdown import load_markdown
from app.loaders.pdf import load_pdf

_LOADERS = {
    ".pdf": load_pdf,
    ".md": load_markdown,
    ".markdown": load_markdown,
    ".html": load_html,
    ".htm": load_html,
}

SUPPORTED_EXTENSIONS = frozenset(_LOADERS)


def load_bytes(data: bytes, *, name: str, source: str) -> LoadedDocument:
    """Load `data` as the kind of file that `name` says it is."""
    path = PurePath(name)
    loader = _LOADERS.get(path.suffix.lower())
    if loader is None:
        raise LoaderError(f"Files of type '{path.suffix}' are not supported.")
    fallback_title = path.stem.replace("-", " ").replace("_", " ").strip().capitalize()
    return loader(data, source=source, fallback_title=fallback_title or name)


__all__ = ["SUPPORTED_EXTENSIONS", "LoadedDocument", "LoaderError", "Section", "load_bytes"]
