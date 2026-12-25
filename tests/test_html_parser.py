"""Tests for local HTML extraction."""

from __future__ import annotations

from app.tools.html_parser import extract_html, html_document_to_json


HTML = b"""
<!doctype html>
<html>
  <head><title>Quarterly results</title><meta name=\"author\" content=\"Analyst\"></head>
  <body>
    <h1>Results</h1><p>Revenue increased.</p>
    <a href=\"https://example.test\">Source</a>
    <ul><li>North</li><li>South</li></ul>
    <table><caption>Sales table</caption><tr><th>Region</th><th>Sales</th></tr><tr><td>North</td><td>10</td></tr></table>
    <table><tr><th>Item</th></tr><tr><td>Notebook</td></tr></table>
  </body>
</html>
"""


def test_extract_html_content_and_multiple_tables() -> None:
    extraction = extract_html(HTML)

    assert extraction.document.title == "Quarterly results"
    assert extraction.document.metadata == {"author": "Analyst"}
    assert extraction.document.headings == ("Results",)
    assert extraction.document.paragraphs == ("Revenue increased.",)
    assert extraction.document.links == (("Source", "https://example.test"),)
    assert len(extraction.tables) == 2
    assert extraction.tables[0].label == "Sales table"
    assert extraction.tables[0].dataframe.to_dict("records") == [{"Region": "North", "Sales": 10}]


def test_html_document_json_export_includes_table_metadata() -> None:
    export = html_document_to_json(extract_html(HTML)).decode("utf-8")
    assert '"title": "Quarterly results"' in export
    assert '"label": "Sales table"' in export
