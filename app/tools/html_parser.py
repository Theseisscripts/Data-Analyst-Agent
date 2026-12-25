"""Local HTML document and table extraction."""

from __future__ import annotations

from io import StringIO
import json

from bs4 import BeautifulSoup
import pandas as pd

from app.models.dataset import HtmlDocument, HtmlExtraction, HtmlTable
from app.tools.data_loader import DataLoadError, TEXT_ENCODINGS


def extract_html(content: bytes) -> HtmlExtraction:
    """Parse local HTML with BeautifulSoup/lxml and expose document candidates."""
    text = _decode_html(content)
    try:
        soup = BeautifulSoup(text, "lxml")
    except Exception as exc:
        raise DataLoadError("Could not parse this HTML document.") from exc

    document = HtmlDocument(
        title=_normalise_text(soup.title.get_text(" ", strip=True)) if soup.title else None,
        metadata=_extract_metadata(soup),
        headings=tuple(_normalise_text(node.get_text(" ", strip=True)) for node in soup.find_all(["h1", "h2", "h3", "h4", "h5", "h6"]) if node.get_text(strip=True)),
        paragraphs=tuple(_normalise_text(node.get_text(" ", strip=True)) for node in soup.find_all("p") if node.get_text(strip=True)),
        links=tuple(
            (_normalise_text(anchor.get_text(" ", strip=True)), str(anchor.get("href")))
            for anchor in soup.find_all("a", href=True)
        ),
        lists=tuple(
            tuple(_normalise_text(item.get_text(" ", strip=True)) for item in listing.find_all("li", recursive=False) if item.get_text(strip=True))
            for listing in soup.find_all(["ul", "ol"])
        ),
    )
    tables = _extract_tables(soup)
    return HtmlExtraction(document=document, tables=tables)


def html_document_to_json(extraction: HtmlExtraction) -> bytes:
    """Serialise document content and table metadata for download."""
    document = extraction.document
    payload = {
        "title": document.title,
        "metadata": document.metadata,
        "headings": list(document.headings),
        "paragraphs": list(document.paragraphs),
        "links": [{"text": text, "href": href} for text, href in document.links],
        "lists": [list(items) for items in document.lists],
        "tables": [
            {"index": table.index, "label": table.label, "rows": len(table.dataframe), "columns": list(table.dataframe.columns)}
            for table in extraction.tables
        ],
    }
    return json.dumps(payload, indent=2, ensure_ascii=False).encode("utf-8")


def _decode_html(content: bytes) -> str:
    if not content:
        raise DataLoadError("The uploaded HTML file is empty.")
    for encoding in TEXT_ENCODINGS:
        try:
            return content.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise DataLoadError("Could not determine the HTML text encoding.")


def _extract_metadata(soup: BeautifulSoup) -> dict[str, str]:
    metadata: dict[str, str] = {}
    for meta in soup.find_all("meta"):
        key = meta.get("name") or meta.get("property") or meta.get("http-equiv")
        value = meta.get("content")
        if key and value:
            metadata[str(key)] = str(value)
    return metadata


def _extract_tables(soup: BeautifulSoup) -> list[HtmlTable]:
    tables: list[HtmlTable] = []
    for index, table_node in enumerate(soup.find_all("table")):
        try:
            frames = pd.read_html(StringIO(str(table_node)), flavor="lxml")
        except (ValueError, ImportError):
            continue
        if not frames:
            continue
        caption = table_node.find("caption")
        label = _normalise_text(caption.get_text(" ", strip=True)) if caption else f"Table {index + 1}"
        tables.append(HtmlTable(index=index, label=label, dataframe=frames[0]))
    return tables


def _normalise_text(value: str) -> str:
    return " ".join(value.split())

