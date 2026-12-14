"""The crawler against a pretend help centre."""

import httpx
import pytest

from app.config import Settings
from app.crawl import CrawlError, Fetched, PageFailure, PoliteClient, crawl_sitemap

HOST = "https://help.corvale.test"
ROBOTS = "User-agent: *\nDisallow: /private/\n"


def sitemap(*paths: str, tag: str = "urlset") -> str:
    locations = "".join(
        f"<url><loc>{p if p.startswith('http') else HOST + p}</loc></url>" for p in paths
    )
    return f'<{tag} xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{locations}</{tag}>'


def page(text: str) -> httpx.Response:
    return httpx.Response(200, html=f"<main><h1>{text}</h1></main>")


class Site:
    def __init__(self, routes: dict[str, httpx.Response], robots: str = ROBOTS) -> None:
        self.routes = {"/robots.txt": httpx.Response(200, text=robots), **routes}
        self.requested: list[str] = []
        self.slept: list[float] = []
        self.now = 0.0

    def client(self, settings: Settings) -> PoliteClient:
        return PoliteClient(
            settings,
            client=httpx.Client(transport=httpx.MockTransport(self._handle)),
            sleep=self._sleep,
            clock=lambda: self.now,
        )

    def _handle(self, request: httpx.Request) -> httpx.Response:
        assert request.url.host == "help.corvale.test", "the crawler left the host"
        assert request.headers["user-agent"] == "docs-qa-crawler/0.1"
        self.requested.append(request.url.path)
        return self.routes.get(request.url.path, httpx.Response(404))

    def _sleep(self, seconds: float) -> None:
        self.slept.append(seconds)
        self.now += seconds


def crawl(site: Site, settings: Settings, **options) -> list[Fetched | PageFailure]:
    options.setdefault("max_pages", 10)
    return list(crawl_sitemap(site.client(settings), f"{HOST}/sitemap.xml", **options))


def test_reads_pages_from_nested_sitemaps_on_the_same_host_only(settings: Settings) -> None:
    site = Site(
        {
            "/sitemap.xml": httpx.Response(
                200,
                text=sitemap("/sitemap-a.xml", "https://elsewhere.test/s.xml", tag="sitemapindex"),
            ),
            "/sitemap-a.xml": httpx.Response(
                200,
                text=sitemap(
                    "/help/a", "/private/b", "https://elsewhere.test/c", "/help/a", "/help/d"
                ),
            ),
            "/help/a": page("A"),
            "/help/d": page("D"),
        }
    )

    pages = crawl(site, settings)

    assert [p.url for p in pages] == [f"{HOST}/help/a", f"{HOST}/help/d"]
    assert "/private/b" not in site.requested
    assert site.requested.count("/robots.txt") == 1


def test_waits_between_requests(settings: Settings) -> None:
    site = Site({"/sitemap.xml": httpx.Response(200, text=sitemap("/a")), "/a": page("A")})

    crawl(site, settings)

    assert site.slept == [1.0, 1.0]  # robots, then the sitemap, then the page


def test_takes_the_longer_delay_that_robots_asks_for(settings: Settings) -> None:
    site = Site(
        {"/sitemap.xml": httpx.Response(200, text=sitemap("/a")), "/a": page("A")},
        robots="User-agent: *\nCrawl-delay: 5\n",
    )

    crawl(site, settings)

    assert site.slept == [5.0, 5.0]


def test_stops_at_the_page_cap_and_keeps_to_the_prefix(settings: Settings) -> None:
    paths = ["/blog/x", "/help/1", "/help/2", "/help/3"]
    routes = {path: page(path) for path in paths}
    site = Site({"/sitemap.xml": httpx.Response(200, text=sitemap(*paths)), **routes})

    pages = crawl(site, settings, max_pages=2, prefix="/help/")

    assert [p.url for p in pages] == [f"{HOST}/help/1", f"{HOST}/help/2"]
    assert "/help/3" not in site.requested and "/blog/x" not in site.requested


def test_reports_pages_that_fail_and_carries_on(settings: Settings) -> None:
    away = httpx.Response(302, headers={"location": "https://elsewhere.test/"})
    moved = httpx.Response(301, headers={"location": "/new"})
    site = Site(
        {
            "/sitemap.xml": httpx.Response(200, text=sitemap("/gone", "/away", "/moved", "/file")),
            "/away": away,
            "/moved": moved,
            "/new": page("New"),
            "/file": httpx.Response(
                200, content=b"%PDF", headers={"content-type": "application/pdf"}
            ),
        }
    )

    results = crawl(site, settings)

    assert results[0] == PageFailure(f"{HOST}/gone", "The server returned page not found (404).")
    assert results[1] == PageFailure(f"{HOST}/away", "The page redirects to another site.")
    assert results[2].url == f"{HOST}/new"
    assert len(results) == 3  # the file that is not a page is skipped


def test_a_redirect_cannot_lead_somewhere_robots_forbids(settings: Settings) -> None:
    redirect = httpx.Response(302, headers={"location": "/private/x"})
    site = Site({"/sitemap.xml": httpx.Response(200, text=sitemap("/a")), "/a": redirect})

    [result] = crawl(site, settings)

    assert result == PageFailure(f"{HOST}/a", "robots.txt does not allow this page.")
    assert "/private/x" not in site.requested


def test_stays_away_when_robots_cannot_be_read(settings: Settings) -> None:
    site = Site({"/sitemap.xml": httpx.Response(200, text=sitemap("/a"))})
    site.routes["/robots.txt"] = httpx.Response(500)

    with pytest.raises(CrawlError, match="robots.txt"):
        crawl(site, settings)


def test_refuses_a_page_over_the_size_limit(settings: Settings) -> None:
    site = Site({"/sitemap.xml": httpx.Response(200, text=sitemap("/a")), "/a": page("x" * 500)})

    [result] = crawl(site, settings.model_copy(update={"crawler_max_bytes": 300}))

    assert result == PageFailure(f"{HOST}/a", "The page is too large.")


@pytest.mark.parametrize("body", ["<html>not a sitemap", ""])
def test_a_broken_sitemap_is_an_error(settings: Settings, body: str) -> None:
    site = Site({"/sitemap.xml": httpx.Response(200, text=body)})

    with pytest.raises(CrawlError, match="not valid XML"):
        crawl(site, settings)


def test_only_web_addresses_are_crawled(settings: Settings) -> None:
    client = Site({}).client(settings)

    with pytest.raises(CrawlError, match="Not a web address"):
        list(crawl_sitemap(client, "file:///etc/passwd", max_pages=1))
