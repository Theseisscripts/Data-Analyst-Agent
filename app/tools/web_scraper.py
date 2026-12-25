"""Bounded, permission-aware scraping of public HTML pages."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
import ipaddress
import socket
import time
from typing import Any
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

from bs4 import BeautifulSoup
import pandas as pd
import requests

from app.models.web import ScrapeConfig, ScrapedPage, ScrapeResult
from app.tools.data_loader import DataLoadError
from app.tools.html_parser import extract_html

USER_AGENT = "DataAnalystAgent/0.1 (+local portfolio project; respects robots.txt)"
MAX_RESPONSE_BYTES = 5 * 1024 * 1024
REQUEST_TIMEOUT_SECONDS = 12
MAX_REDIRECTS = 4
MAX_PAGES = 10
MIN_REQUEST_DELAY_SECONDS = 1.0


class ScrapeSafetyError(DataLoadError):
    """A user-safe error for blocked or unsafe web operations."""


Resolver = Callable[[str, int], list[tuple[Any, ...]]]
Sleeper = Callable[[float], None]


def validate_public_url(url: str, resolver: Resolver = socket.getaddrinfo) -> str:
    """Validate an HTTP(S) URL and reject destinations outside public IP space."""
    parsed = urlparse(url)
    if parsed.scheme.lower() not in {"http", "https"}:
        raise ScrapeSafetyError("Only public HTTP and HTTPS URLs are allowed.")
    if not parsed.hostname or parsed.username or parsed.password:
        raise ScrapeSafetyError("The URL must include a hostname and must not include credentials.")
    hostname = parsed.hostname.rstrip(".").lower()
    if hostname == "localhost" or hostname.endswith(".localhost"):
        raise ScrapeSafetyError("Local and private network destinations are not allowed.")
    try:
        addresses = resolver(hostname, parsed.port or (443 if parsed.scheme == "https" else 80))
    except (socket.gaierror, ValueError, OSError) as exc:
        raise ScrapeSafetyError("The URL hostname could not be resolved safely.") from exc
    if not addresses:
        raise ScrapeSafetyError("The URL hostname did not resolve to an address.")
    for address in addresses:
        ip = ipaddress.ip_address(address[4][0])
        if not ip.is_global:
            raise ScrapeSafetyError("Local, private, reserved, or non-public addresses are not allowed.")
    return parsed.geturl()


@dataclass(slots=True)
class SafeWebScraper:
    """Fetch public HTML with SSRF, robots, redirect, and size protections."""

    session: requests.Session = field(default_factory=requests.Session)
    resolver: Resolver = socket.getaddrinfo
    sleeper: Sleeper = time.sleep
    min_delay_seconds: float = MIN_REQUEST_DELAY_SECONDS
    max_response_bytes: int = MAX_RESPONSE_BYTES
    _last_request_at: dict[str, float] = field(default_factory=dict, init=False)
    _robots_cache: dict[str, RobotFileParser] = field(default_factory=dict, init=False)

    def scrape(self, url: str, config: ScrapeConfig | None = None) -> ScrapeResult:
        """Fetch up to the configured number of allowed public HTML pages."""
        options = config or ScrapeConfig()
        if not 1 <= options.max_pages <= MAX_PAGES:
            raise ScrapeSafetyError(f"Pagination is limited to between 1 and {MAX_PAGES} pages.")
        current_url = validate_public_url(url, self.resolver)
        initial_host = urlparse(current_url).hostname
        visited: set[str] = set()
        result = ScrapeResult()

        while current_url and len(result.pages) < options.max_pages:
            if current_url in visited:
                break
            if urlparse(current_url).hostname != initial_host:
                raise ScrapeSafetyError("Pagination may only follow links on the original host.")
            visited.add(current_url)
            html, final_url = self._fetch_html(current_url, render_javascript=options.render_javascript)
            extraction = extract_html(html)
            selected_elements = _select_elements(html, options.css_selector, final_url)
            result.pages.append(
                ScrapedPage(
                    url=final_url,
                    html=html,
                    extraction=extraction,
                    selected_elements=selected_elements,
                )
            )
            current_url = _next_page_url(
                html,
                final_url,
                options.pagination_selector,
                self.resolver,
            )
        return result

    def _fetch_html(self, url: str, *, render_javascript: bool) -> tuple[bytes, str]:
        checked_url = validate_public_url(url, self.resolver)
        self._require_robots_permission(checked_url)
        if render_javascript:
            return self._render_with_playwright(checked_url)
        return self._fetch_requests(checked_url)

    def _fetch_requests(self, url: str) -> tuple[bytes, str]:
        current_url = url
        for _ in range(MAX_REDIRECTS + 1):
            self._wait_for_host(current_url)
            try:
                response = self.session.get(
                    current_url,
                    headers={"User-Agent": USER_AGENT, "Accept": "text/html,application/xhtml+xml"},
                    timeout=REQUEST_TIMEOUT_SECONDS,
                    allow_redirects=False,
                    stream=True,
                )
            except requests.RequestException as exc:
                raise ScrapeSafetyError("The website could not be fetched.") from exc
            if response.is_redirect:
                location = response.headers.get("Location")
                if not location:
                    raise ScrapeSafetyError("The website returned an invalid redirect.")
                current_url = validate_public_url(urljoin(current_url, location), self.resolver)
                self._require_robots_permission(current_url)
                continue
            if response.status_code >= 400:
                raise ScrapeSafetyError(f"The website returned HTTP {response.status_code}.")
            content_type = response.headers.get("Content-Type", "").lower()
            if "html" not in content_type:
                raise ScrapeSafetyError("The URL did not return an HTML document.")
            declared_size = response.headers.get("Content-Length")
            if declared_size:
                try:
                    is_too_large = int(declared_size) > self.max_response_bytes
                except ValueError as exc:
                    raise ScrapeSafetyError("The website returned an invalid content length.") from exc
                if is_too_large:
                    raise ScrapeSafetyError("The website response exceeds the configured size limit.")
            return _read_limited_content(response, self.max_response_bytes), current_url
        raise ScrapeSafetyError("Too many redirects were encountered.")

    def _require_robots_permission(self, url: str) -> None:
        parsed = urlparse(url)
        origin = f"{parsed.scheme}://{parsed.netloc}"
        parser = self._robots_cache.get(origin)
        if parser is None:
            robots_url = f"{origin}/robots.txt"
            try:
                self._wait_for_host(robots_url)
                response = self.session.get(
                    robots_url,
                    headers={"User-Agent": USER_AGENT},
                    timeout=REQUEST_TIMEOUT_SECONDS,
                    allow_redirects=False,
                )
            except requests.RequestException as exc:
                raise ScrapeSafetyError("Could not retrieve robots.txt; scraping was not attempted.") from exc
            if response.is_redirect:
                raise ScrapeSafetyError("robots.txt redirected; scraping was not attempted.")
            parser = RobotFileParser()
            parser.set_url(robots_url)
            if response.status_code == 404:
                parser.parse([])
            elif response.status_code >= 400:
                raise ScrapeSafetyError("robots.txt could not be read; scraping was not attempted.")
            else:
                parser.parse(response.text.splitlines())
            self._robots_cache[origin] = parser
        if not parser.can_fetch(USER_AGENT, url):
            raise ScrapeSafetyError("robots.txt does not permit this page for the application user agent.")

    def _wait_for_host(self, url: str) -> None:
        host = urlparse(url).netloc
        now = time.monotonic()
        previous = self._last_request_at.get(host)
        if previous is not None:
            remaining = self.min_delay_seconds - (now - previous)
            if remaining > 0:
                self.sleeper(remaining)
        self._last_request_at[host] = time.monotonic()

    def _render_with_playwright(self, url: str) -> tuple[bytes, str]:
        """Render an allowed page; browser binaries must be installed separately."""
        try:
            from playwright.sync_api import sync_playwright
        except ImportError as exc:
            raise ScrapeSafetyError("Playwright is not installed. Use static scraping or install the optional dependency.") from exc

        allowed_host = urlparse(url).hostname
        try:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(headless=True)
                context = browser.new_context(user_agent=USER_AGENT)

                def guard_route(route: Any) -> None:
                    request_url = route.request.url
                    try:
                        checked = validate_public_url(request_url, self.resolver)
                        if urlparse(checked).hostname != allowed_host:
                            route.abort()
                            return
                    except ScrapeSafetyError:
                        route.abort()
                        return
                    route.continue_()

                context.route("**/*", guard_route)
                page = context.new_page()
                self._wait_for_host(url)
                response = page.goto(url, wait_until="domcontentloaded", timeout=REQUEST_TIMEOUT_SECONDS * 1000)
                if response is None or response.status >= 400:
                    raise ScrapeSafetyError("The rendered page could not be fetched.")
                final_url = validate_public_url(page.url, self.resolver)
                if urlparse(final_url).hostname != allowed_host:
                    raise ScrapeSafetyError("The rendered page redirected to another host.")
                html = page.content().encode("utf-8")
                browser.close()
        except ScrapeSafetyError:
            raise
        except Exception as exc:
            raise ScrapeSafetyError(
                "JavaScript rendering failed. Install Playwright browser binaries and try a permitted public page."
            ) from exc
        if len(html) > self.max_response_bytes:
            raise ScrapeSafetyError("The rendered page exceeds the configured size limit.")
        return html, final_url


def _read_limited_content(response: requests.Response, limit: int) -> bytes:
    chunks: list[bytes] = []
    size = 0
    for chunk in response.iter_content(chunk_size=64 * 1024):
        size += len(chunk)
        if size > limit:
            raise ScrapeSafetyError("The website response exceeds the configured size limit.")
        chunks.append(chunk)
    return b"".join(chunks)


def _select_elements(html: bytes, selector: str | None, source_url: str) -> pd.DataFrame:
    if not selector:
        return pd.DataFrame()
    try:
        elements = BeautifulSoup(html, "lxml").select(selector)
    except Exception as exc:
        raise ScrapeSafetyError("The CSS selector is invalid.") from exc
    return pd.DataFrame(
        [
            {
                "source_url": source_url,
                "text": " ".join(element.get_text(" ", strip=True).split()),
                "href": element.get("href"),
                "html": str(element),
            }
            for element in elements
        ]
    )


def _next_page_url(
    html: bytes,
    current_url: str,
    selector: str | None,
    resolver: Resolver,
) -> str | None:
    if not selector:
        return None
    try:
        link = BeautifulSoup(html, "lxml").select_one(selector)
    except Exception as exc:
        raise ScrapeSafetyError("The pagination CSS selector is invalid.") from exc
    if link is None or not link.get("href"):
        return None
    return validate_public_url(urljoin(current_url, str(link["href"])), resolver)

