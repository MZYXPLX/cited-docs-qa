"""Read a help centre through its sitemap, politely: one host, robots.txt, a pause between
requests and a cap on pages.
"""

import logging
import time
import zlib
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from urllib.parse import urljoin, urlsplit
from xml.etree import ElementTree

import httpx
from protego import Protego

from app.config import Settings

logger = logging.getLogger(__name__)

_MAX_REDIRECTS = 5
_MAX_SITEMAPS = 20
_MAX_LISTED = 10_000  # pages a listing holds, however many are read


class CrawlError(Exception):
    """A page or sitemap could not be fetched. The message is shown to the person who asked."""


@dataclass(frozen=True)
class Listing:
    """The pages a sitemap lists, in its order."""

    pages: list[str]
    # Every sitemap was read and nothing was cut off, so a page missing from `pages` is no
    # longer listed at all.
    complete: bool


@dataclass(frozen=True)
class Fetched:
    url: str  # after redirects
    content: bytes
    content_type: str


@dataclass(frozen=True)
class PageFailure:
    url: str
    reason: str


class PoliteClient:
    """GET pages the way a well-behaved crawler should. Redirects may not leave the host."""

    def __init__(
        self,
        settings: Settings,
        client: httpx.Client | None = None,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._user_agent = settings.crawler_user_agent
        self._delay = settings.crawler_delay_seconds
        self._max_bytes = settings.crawler_max_bytes
        self._client = client or httpx.Client(timeout=30)
        self._sleep = sleep
        self._clock = clock
        self._last_request: float | None = None
        self._robots: dict[str, Protego] = {}

    def allowed(self, url: str) -> bool:
        return self._rules(url).can_fetch(url, self._user_agent)

    def get(self, url: str) -> Fetched:
        host = _host(url)
        for _ in range(_MAX_REDIRECTS + 1):
            if not self.allowed(url):
                raise CrawlError("robots.txt does not allow this page.")
            delay = max(self._delay, self._rules(url).crawl_delay(self._user_agent) or 0)
            status, headers, content = self._request(url, delay)
            if status in (301, 302, 303, 307, 308):
                url = urljoin(url, headers.get("location", ""))
                if _host(url) != host:
                    raise CrawlError("The page redirects to another site.")
                continue
            if status != 200:
                reason = "page not found" if status in (404, 410) else "request refused"
                raise CrawlError(f"The server returned {reason} ({status}).")
            return Fetched(url, content, headers.get("content-type", "").split(";")[0].strip())
        raise CrawlError("Too many redirects.")

    def _rules(self, url: str) -> Protego:
        parts = urlsplit(url)
        origin = f"{parts.scheme}://{parts.netloc}"
        if origin not in self._robots:
            self._robots[origin] = Protego.parse(self._robots_text(origin))
        return self._robots[origin]

    def _robots_text(self, origin: str) -> str:
        url = f"{origin}/robots.txt"
        for _ in range(_MAX_REDIRECTS + 1):
            status, headers, content = self._request(url, self._delay)
            if status in (301, 302, 303, 307, 308):
                url = urljoin(url, headers.get("location", ""))
                continue
            if status == 200:
                return content.decode("utf-8", errors="replace")
            # RFC 9309: no robots.txt means no rules; a server in trouble means stay away.
            if status in (401, 403) or status >= 500:
                return "User-agent: *\nDisallow: /"
            return ""
        return ""

    def _request(self, url: str, delay: float) -> tuple[int, httpx.Headers, bytes]:
        if self._last_request is not None:
            wait = self._last_request + delay - self._clock()
            if wait > 0:
                self._sleep(wait)
        headers = {"User-Agent": self._user_agent}
        try:
            with self._client.stream("GET", url, headers=headers, follow_redirects=False) as reply:
                content = bytearray()
                if reply.status_code == 200:
                    for piece in reply.iter_bytes():
                        content += piece
                        if len(content) > self._max_bytes:
                            raise CrawlError("The page is too large.")
                return reply.status_code, reply.headers, bytes(content)
        except httpx.HTTPError as error:
            raise CrawlError(f"Could not fetch the page ({type(error).__name__}).") from error
        finally:
            self._last_request = self._clock()


def crawl_sitemap(
    client: PoliteClient, sitemap_url: str, *, max_pages: int, prefix: str | None = None
) -> Iterator[Fetched | PageFailure]:
    """Fetch up to `max_pages` HTML pages listed in the sitemap, on the sitemap's own host.

    `prefix` keeps only paths that start with it, for example "/user/profile/".
    """
    yield from fetch_pages(client, _page_urls(client, sitemap_url, max_pages, prefix).pages)


def list_sitemap(client: PoliteClient, sitemap_url: str, *, prefix: str | None = None) -> Listing:
    """Every page the sitemap lists that the crawler may read, up to a generous cap."""
    return _page_urls(client, sitemap_url, _MAX_LISTED, prefix)


def fetch_pages(client: PoliteClient, urls: list[str]) -> Iterator[Fetched | PageFailure]:
    """The HTML pages among `urls`, and a failure for each that could not be fetched."""
    for url in urls:
        try:
            page = client.get(url)
        except CrawlError as error:
            yield PageFailure(url, str(error))
            continue
        if page.content_type not in ("text/html", "application/xhtml+xml"):
            logger.info("Skipping %s: not an HTML page", url)
            continue
        yield page


def _page_urls(
    client: PoliteClient, sitemap_url: str, max_pages: int, prefix: str | None
) -> Listing:
    host = _host(sitemap_url)
    queue = [sitemap_url]
    seen = {sitemap_url}
    pages: dict[str, None] = {}  # ordered and without repeats
    read = 0
    cut = False
    while queue and read < _MAX_SITEMAPS and not cut:
        address = queue.pop(0)
        root = _parse_sitemap(client.get(address).content, client._max_bytes)
        read += 1
        is_index = root.tag.rsplit("}", 1)[-1] == "sitemapindex"
        for element in root.iter():
            if element.tag.rsplit("}", 1)[-1] != "loc" or not element.text:
                continue
            url = element.text.strip()
            if _host(url) != host:
                continue
            if is_index:
                if url not in seen:
                    seen.add(url)
                    queue.append(url)
            elif (not prefix or urlsplit(url).path.startswith(prefix)) and client.allowed(url):
                pages[url] = None
                if len(pages) >= max_pages:
                    cut = True
                    break
    return Listing(list(pages), complete=not queue and not cut)


def _parse_sitemap(content: bytes, max_bytes: int) -> ElementTree.Element:
    try:
        if content.startswith(b"\x1f\x8b"):  # a .xml.gz sitemap
            content = zlib.decompressobj(wbits=31).decompress(content, max_bytes)
        return ElementTree.fromstring(content)
    except (ElementTree.ParseError, zlib.error) as error:
        raise CrawlError("The sitemap is not valid XML.") from error


def _host(url: str) -> str:
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.netloc:
        raise CrawlError(f"Not a web address: {url}")
    return parts.netloc.lower()
