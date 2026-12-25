"""Models used by the safe web-scraping tool."""

from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from app.models.dataset import HtmlExtraction


@dataclass(frozen=True, slots=True)
class ScrapeConfig:
    """Bounded options for one public-page scrape."""

    css_selector: str | None = None
    pagination_selector: str | None = None
    max_pages: int = 1
    render_javascript: bool = False


@dataclass(slots=True)
class ScrapedPage:
    """A safely fetched public HTML page."""

    url: str
    html: bytes
    extraction: HtmlExtraction
    selected_elements: pd.DataFrame


@dataclass(slots=True)
class ScrapeResult:
    """Structured outputs from one bounded scrape workflow."""

    pages: list[ScrapedPage] = field(default_factory=list)

    @property
    def selector_dataframe(self) -> pd.DataFrame:
        """Combine CSS-selected elements across fetched pages."""
        frames = [page.selected_elements for page in self.pages if not page.selected_elements.empty]
        return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()

