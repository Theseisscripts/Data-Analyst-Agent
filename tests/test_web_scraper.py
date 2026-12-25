"""Mock-based tests for permission-aware public web scraping."""

from __future__ import annotations

from dataclasses import dataclass
import socket
from typing import Any

import pytest

from app.models.web import ScrapeConfig
from app.tools.web_scraper import SafeWebScraper, ScrapeSafetyError, validate_public_url


def public_resolver(host: str, port: int) -> list[tuple[Any, ...]]:
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("8.8.8.8", port))]


def private_resolver(host: str, port: int) -> list[tuple[Any, ...]]:
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", port))]


@dataclass
class FakeResponse:
    status_code: int
    content: bytes = b""
    headers: dict[str, str] | None = None

    def __post_init__(self) -> None:
        self.headers = self.headers or {}
        self.text = self.content.decode("utf-8")
        self.is_redirect = 300 <= self.status_code < 400

    def iter_content(self, chunk_size: int):
        yield self.content


class FakeSession:
    def __init__(self, responses: list[FakeResponse]) -> None:
        self.responses = responses
        self.calls: list[str] = []

    def get(self, url: str, **kwargs: Any) -> FakeResponse:
        self.calls.append(url)
        return self.responses.pop(0)


def allowed_robots() -> FakeResponse:
    return FakeResponse(200, b"User-agent: *\nAllow: /\n")


def html_response(content: bytes) -> FakeResponse:
    return FakeResponse(200, content, {"Content-Type": "text/html; charset=utf-8"})


def test_validate_public_url_rejects_private_address() -> None:
    with pytest.raises(ScrapeSafetyError, match="private"):
        validate_public_url("http://internal.test", private_resolver)


def test_validate_public_url_rejects_non_http_scheme() -> None:
    with pytest.raises(ScrapeSafetyError, match="HTTP"):
        validate_public_url("file:///etc/passwd", public_resolver)


def test_scrape_obeys_robots_disallow() -> None:
    session = FakeSession([FakeResponse(200, b"User-agent: *\nDisallow: /blocked\n")])
    scraper = SafeWebScraper(session=session, resolver=public_resolver, sleeper=lambda _: None)

    with pytest.raises(ScrapeSafetyError, match="robots.txt does not permit"):
        scraper.scrape("https://example.test/blocked")


def test_scrape_extracts_tables_and_css_selector() -> None:
    html = b"""
    <html><head><title>Test</title></head><body>
    <h1>Title</h1><article><a href='/details'>Details</a></article>
    <table><tr><th>Region</th><th>Sales</th></tr><tr><td>North</td><td>10</td></tr></table>
    </body></html>
    """
    session = FakeSession([allowed_robots(), html_response(html)])
    scraper = SafeWebScraper(session=session, resolver=public_resolver, sleeper=lambda _: None)

    result = scraper.scrape("https://example.test/report", ScrapeConfig(css_selector="article a"))

    assert len(result.pages) == 1
    assert result.pages[0].extraction.tables[0].dataframe.to_dict("records") == [{"Region": "North", "Sales": 10}]
    assert result.selector_dataframe["href"].tolist() == ["/details"]


def test_scrape_validates_redirect_destinations() -> None:
    def resolver(host: str, port: int) -> list[tuple[Any, ...]]:
        if host == "private.test":
            return private_resolver(host, port)
        return public_resolver(host, port)

    redirect = FakeResponse(302, headers={"Location": "http://private.test/secret"})
    session = FakeSession([allowed_robots(), redirect])
    scraper = SafeWebScraper(session=session, resolver=resolver, sleeper=lambda _: None)

    with pytest.raises(ScrapeSafetyError, match="private"):
        scraper.scrape("https://example.test/start")


def test_scrape_paginates_within_configured_bound() -> None:
    first = b"<html><body><p>First</p><a class='next' href='/page-2'>Next</a></body></html>"
    second = b"<html><body><p>Second</p></body></html>"
    session = FakeSession([allowed_robots(), html_response(first), html_response(second)])
    scraper = SafeWebScraper(session=session, resolver=public_resolver, sleeper=lambda _: None)

    result = scraper.scrape(
        "https://example.test/page-1",
        ScrapeConfig(pagination_selector="a.next", max_pages=2),
    )

    assert [page.url for page in result.pages] == [
        "https://example.test/page-1",
        "https://example.test/page-2",
    ]


def test_scrape_rejects_excessive_page_count() -> None:
    scraper = SafeWebScraper(session=FakeSession([]), resolver=public_resolver, sleeper=lambda _: None)
    with pytest.raises(ScrapeSafetyError, match="limited"):
        scraper.scrape("https://example.test", ScrapeConfig(max_pages=11))


def test_scrape_rejects_non_html_and_oversized_responses() -> None:
    non_html = FakeSession([allowed_robots(), FakeResponse(200, b"data", {"Content-Type": "application/json"})])
    scraper = SafeWebScraper(session=non_html, resolver=public_resolver, sleeper=lambda _: None)
    with pytest.raises(ScrapeSafetyError, match="HTML"):
        scraper.scrape("https://example.test/data")

    oversized = FakeSession(
        [allowed_robots(), FakeResponse(200, b"", {"Content-Type": "text/html", "Content-Length": "999"})]
    )
    scraper = SafeWebScraper(
        session=oversized, resolver=public_resolver, sleeper=lambda _: None, max_response_bytes=100
    )
    with pytest.raises(ScrapeSafetyError, match="size limit"):
        scraper.scrape("https://example.test/large")
