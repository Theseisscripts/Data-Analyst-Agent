"""Streamlit interfaces for local ingestion and local HTML extraction."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st

from app.config import load_settings
from app.frontend.components.datasets import get_registry
from app.services.dataset_registry import store_original_upload
from app.tools.data_loader import DataLoadError, get_extension, load_dataframe
from app.tools.html_parser import extract_html, html_document_to_json


def upload_dataset() -> None:
    """Render multi-file local dataset ingestion."""
    settings = load_settings()
    st.title("Upload Dataset")
    st.caption(
        f"Maximum file size: {settings.max_upload_bytes // (1024 * 1024)} MB per file. "
        "Original uploads are preserved separately from later working copies."
    )
    files = st.file_uploader(
        "Choose CSV, XLSX, JSON, or Parquet files",
        type=["csv", "xlsx", "json", "parquet"],
        accept_multiple_files=True,
        help="Use the HTML Extractor page for local HTML documents.",
    )
    if not files:
        st.info("Select one or more local files to begin.")
        _render_registered_datasets()
        return

    if st.button("Import selected datasets", type="primary"):
        registry = get_registry()
        imported = 0
        for uploaded_file in files:
            content = uploaded_file.getvalue()
            try:
                _check_size(content, settings.max_upload_bytes)
                dataframe = load_dataframe(uploaded_file.name, content)
                path = store_original_upload(content, uploaded_file.name, settings.data_dir / "uploads")
                registry.register(
                    dataframe,
                    source_filename=uploaded_file.name,
                    source_format=get_extension(uploaded_file.name).lstrip("."),
                    original_path=str(path),
                )
                imported += 1
            except DataLoadError as exc:
                st.error(f"{uploaded_file.name}: {exc}")
        if imported:
            st.success(f"Imported {imported} dataset(s).")
    _render_registered_datasets()


def html_extractor() -> None:
    """Render local HTML inspection, table selection, and exports."""
    settings = load_settings()
    st.title("HTML Extractor")
    st.caption("HTML is parsed locally with BeautifulSoup and lxml. No remote request is made on this page.")
    uploaded_file = st.file_uploader(
        "Choose an HTML file",
        type=["html", "htm"],
        accept_multiple_files=False,
    )
    if not uploaded_file:
        st.info("Choose a saved HTML or HTM file to inspect headings, metadata, links, lists, and tables.")
        return

    content = uploaded_file.getvalue()
    try:
        _check_size(content, settings.max_upload_bytes)
        extraction = extract_html(content)
    except DataLoadError as exc:
        st.error(exc)
        return

    document = extraction.document
    st.subheader(document.title or Path(uploaded_file.name).stem)
    left, middle, right = st.columns(3)
    left.metric("Tables", len(extraction.tables))
    middle.metric("Headings", len(document.headings))
    right.metric("Links", len(document.links))

    with st.expander("Document content", expanded=True):
        st.write("**Metadata**")
        st.json(document.metadata or {})
        st.write("**Headings**")
        st.write(list(document.headings) or ["No headings found."])
        st.write("**Paragraphs**")
        st.write(list(document.paragraphs) or ["No paragraphs found."])
        st.write("**Links**")
        st.dataframe(pd.DataFrame(document.links, columns=["text", "href"]), use_container_width=True)
        st.write("**Lists**")
        st.write([list(items) for items in document.lists] or ["No lists found."])
        st.download_button(
            "Download document content as JSON",
            data=html_document_to_json(extraction),
            file_name=f"{Path(uploaded_file.name).stem}_content.json",
            mime="application/json",
        )

    if not extraction.tables:
        st.warning("No readable HTML tables were found.")
        return

    labels = {f"{table.index + 1}. {table.label}": table for table in extraction.tables}
    selected_label = st.selectbox("Select a table", list(labels))
    selected = labels[selected_label]
    st.subheader(selected.label)
    st.caption(f"{len(selected.dataframe):,} rows × {len(selected.dataframe.columns):,} columns")
    st.dataframe(selected.dataframe, use_container_width=True)
    st.download_button(
        "Download selected table as CSV",
        data=selected.dataframe.to_csv(index=False).encode("utf-8"),
        file_name=f"{Path(uploaded_file.name).stem}_table_{selected.index + 1}.csv",
        mime="text/csv",
    )

    if st.button("Add selected table to datasets"):
        try:
            path = store_original_upload(content, uploaded_file.name, settings.data_dir / "uploads")
            dataset = get_registry().register(
                selected.dataframe,
                source_filename=uploaded_file.name,
                source_format="html",
                original_path=str(path),
                name=f"{Path(uploaded_file.name).stem}_{selected.label}",
            )
            st.success(f"Added '{dataset.name}' as a dataset.")
        except DataLoadError as exc:
            st.error(exc)


def _check_size(content: bytes, limit: int) -> None:
    if len(content) > limit:
        raise DataLoadError(f"This file exceeds the {limit // (1024 * 1024)} MB upload limit.")


def _render_registered_datasets() -> None:
    registry = get_registry()
    datasets = registry.all()
    if not datasets:
        return
    st.subheader("Datasets in this session")
    for dataset in datasets:
        with st.expander(dataset.name):
            st.caption(
                f"{dataset.summary.rows:,} rows × {dataset.summary.columns:,} columns · "
                f"source: {dataset.source_filename} ({dataset.source_format.upper()})"
            )
            st.dataframe(dataset.dataframe.head(20), use_container_width=True)
            st.dataframe(
                pd.DataFrame(
                    [
                        {
                            "column": profile.name,
                            "dtype": profile.dtype,
                            "kind": profile.kind,
                            "missing": profile.missing_values,
                            "unique": profile.unique_values,
                        }
                        for profile in dataset.summary.column_profiles
                    ]
                ),
                use_container_width=True,
            )

