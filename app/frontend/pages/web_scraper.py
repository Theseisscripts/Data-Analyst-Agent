"""Streamlit workflow for permission-aware public web extraction."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from app.frontend.components.datasets import get_registry
from app.models.web import ScrapeConfig, ScrapeResult
from app.tools.data_loader import DataLoadError
from app.tools.web_scraper import SafeWebScraper


def render() -> None:
    """Render bounded scraping controls and inspect actual extracted outputs."""
    st.title("Web Scraper")
    st.warning(
        "This tool fetches only permitted public HTML. It validates destinations and redirects, "
        "checks robots.txt, identifies itself, rate-limits requests, and never bypasses access controls."
    )
    with st.form("scrape_form"):
        url = st.text_input("Public website URL", placeholder="https://example.com")
        css_selector = st.text_input(
            "CSS selector (optional)",
            help="Extract matching elements into a structured dataset, for example: article h2 or table tr.",
        )
        pagination_selector = st.text_input(
            "Next-page selector (optional)",
            help="A selector for a same-host link, for example: a[rel='next'].",
        )
        max_pages = st.slider("Maximum pages", min_value=1, max_value=10, value=1)
        render_javascript = st.checkbox(
            "Render JavaScript with Playwright (optional)",
            help="Requires installed Playwright browser binaries. It remains subject to the same host and safety limits.",
        )
        submitted = st.form_submit_button("Inspect and extract", type="primary")

    if submitted:
        if not url.strip():
            st.error("Enter a public HTTP or HTTPS URL.")
        else:
            try:
                result = _get_scraper().scrape(
                    url.strip(),
                    ScrapeConfig(
                        css_selector=css_selector.strip() or None,
                        pagination_selector=pagination_selector.strip() or None,
                        max_pages=max_pages,
                        render_javascript=render_javascript,
                    ),
                )
                st.session_state.web_scrape_result = result
                st.success(f"Extracted {len(result.pages)} permitted page(s).")
            except DataLoadError as exc:
                st.error(str(exc))

    result = st.session_state.get("web_scrape_result")
    if isinstance(result, ScrapeResult):
        _render_result(result)


def _get_scraper() -> SafeWebScraper:
    if "web_scraper" not in st.session_state:
        st.session_state.web_scraper = SafeWebScraper()
    return st.session_state.web_scraper


def _render_result(result: ScrapeResult) -> None:
    st.subheader("Extracted pages")
    page_labels = {f"{number}. {page.url}": page for number, page in enumerate(result.pages, start=1)}
    selected_page = page_labels[st.selectbox("Select a fetched page", list(page_labels))]
    document = selected_page.extraction.document

    st.write("**Document metadata**")
    st.json(document.metadata or {})
    st.write("**Headings**")
    st.write(list(document.headings) or ["No headings found."])
    st.write("**Paragraphs**")
    st.write(list(document.paragraphs) or ["No paragraphs found."])
    st.write("**Links**")
    st.dataframe(pd.DataFrame(document.links, columns=["text", "href"]), use_container_width=True)

    if selected_page.extraction.tables:
        table_labels = {f"{table.index + 1}. {table.label}": table for table in selected_page.extraction.tables}
        table = table_labels[st.selectbox("Select an extracted table", list(table_labels))]
        st.dataframe(table.dataframe, use_container_width=True)
        if st.button("Add selected web table to datasets"):
            dataset = get_registry().register(
                table.dataframe,
                source_filename=selected_page.url,
                source_format="web_html",
                original_path=selected_page.url,
                name=table.label,
            )
            st.success(f"Added '{dataset.name}' as a dataset.")

    selector_data = result.selector_dataframe
    if not selector_data.empty:
        st.subheader("CSS selector results")
        st.dataframe(selector_data, use_container_width=True)
        st.download_button(
            "Download selector results as CSV",
            data=selector_data.to_csv(index=False).encode("utf-8"),
            file_name="web_selector_results.csv",
            mime="text/csv",
        )
        if st.button("Add selector results to datasets"):
            dataset = get_registry().register(
                selector_data,
                source_filename=selected_page.url,
                source_format="web_selector",
                original_path=selected_page.url,
                name="web_selector_results",
            )
            st.success(f"Added '{dataset.name}' as a dataset.")

