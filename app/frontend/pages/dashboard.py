
"""Modern home dashboard for Data Analyst Agent."""

from __future__ import annotations

import streamlit as st
import streamlit_shadcn_ui as ui

from app.frontend.components.datasets import get_registry
from app.config import load_settings


def render() -> None:
    registry = get_registry()
    datasets = registry.all()
    settings = load_settings()

    api_ready = bool(settings.llm_api_key)
    total_rows = sum(item.summary.rows for item in datasets)
    total_columns = sum(item.summary.columns for item in datasets)

    # Header
    st.markdown(
        """
        <div class="daa-hero">
            <div class="daa-eyebrow">DATA ANALYST WORKSPACE</div>
            <h1>Welcome to your<br>
            <span>Data Intelligence Hub.</span></h1>
            <p>Explore your datasets, discover patterns and turn raw information
            into meaningful insights.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Metrics


    col1, col2, col3, col4 = st.columns(4)

    with col1:
        ui.metric_card(
            label="Datasets",
            value=f"{len(datasets):,}",
            description="Available in this session",
            key="dashboard_datasets",
        )

    with col2:
        ui.metric_card(
            label="Total Rows",
            value=f"{total_rows:,}",
            description="Across registered datasets",
            key="dashboard_rows",
        )

    with col3:
        ui.metric_card(
            label="Total Columns",
            value=f"{total_columns:,}",
            description="Across registered datasets",
            key="dashboard_columns",
        )

    with col4:
        ui.metric_card(
            label="AI Analyst",
            value="Connected" if api_ready else "Offline",
            description="Gemini API status",
            key="dashboard_ai",
        )

    st.markdown("---")

    # Workspace shortcuts
    st.markdown("### Your Workspace")
    st.caption("Choose a tool to continue working with your data.")

    cards = [
        (
            "📥",
            "Upload Dataset",
            "Import CSV, Excel, JSON and Parquet files.",
        ),
        (
            "🔎",
            "Data Explorer",
            "Understand, clean and visualize your data.",
        ),
        (
            "🤖",
            "AI Analyst",
            "Ask questions about your data in plain English.",
        ),
        (
            "🗃️",
            "SQL Workspace",
            "Query your datasets using SQL.",
        ),
        (
            "🌐",
            "Web Scraper",
            "Collect information from permitted public websites.",
        ),
        (
            "📄",
            "HTML Extractor",
            "Extract useful information from saved HTML files.",
        ),
    ]

    for start in range(0, len(cards), 3):
        columns = st.columns(3)

        for col, (icon, title, description) in zip(
            columns, cards[start:start + 3]
        ):
            with col:
                st.markdown(
                    f"""
                    <div class="daa-card">
                        <div class="daa-card-icon">{icon}</div>
                        <h3>{title}</h3>
                        <p>{description}</p>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

    # Recent datasets
    st.markdown("---")
    st.markdown("### Recent Datasets")

    if datasets:
        st.dataframe(
            [
                {
                    "Dataset": item.name,
                    "Rows": f"{item.summary.rows:,}",
                    "Columns": item.summary.columns,
                    "Format": item.source_format.upper(),
                }
                for item in datasets
            ],
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.info(
            "Your workspace is empty. Upload a dataset to get started."
        )
