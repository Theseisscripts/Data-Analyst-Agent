"""Streamlit data profiling, cleaning, and visualization workspace."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from app.frontend.components.datasets import get_registry
from app.models.analysis import ProfileReport
from app.tools.data_cleaner import DataCleanError, clean_dataframe
from app.tools.data_profiler import profile_dataframe
from app.tools.visualizer import VisualizationError, correlation_heatmap, create_figure


def render() -> None:
    """Render data explorer tools for a selected session dataset."""
    st.title("Data Explorer")
    registry = get_registry()
    datasets = registry.all()
    if not datasets:
        st.info("Upload a dataset or register an extracted table before opening the Data Explorer.")
        return

    labels = {f"{item.name} · {item.summary.rows:,} rows": item for item in datasets}
    selected = labels[st.selectbox("Select dataset", list(labels))]
    dataframe = selected.dataframe
    st.caption(
        f"Dataset ID: {selected.dataset_id} · source: {selected.source_filename} · "
        f"{selected.summary.rows:,} rows × {selected.summary.columns:,} columns"
    )

    overview_tab, clean_tab, charts_tab, history_tab = st.tabs(
        ["Profile", "Clean data", "Visualize", "Transformation history"]
    )
    with overview_tab:
        _render_profile(dataframe)
    with clean_tab:
        _render_cleaning(selected.dataset_id, dataframe)
    with charts_tab:
        _render_charts(dataframe)
    with history_tab:
        _render_history(selected)


def _render_profile(dataframe: pd.DataFrame) -> None:
    report = profile_dataframe(dataframe)
    left, middle, right = st.columns(3)
    left.metric("Rows", f"{report.dimensions[0]:,}")
    middle.metric("Columns", report.dimensions[1])
    right.metric("Duplicate rows", f"{report.duplicate_rows:,}")

    st.subheader("Columns and data quality")
    st.dataframe(report.column_summary, use_container_width=True)
    st.dataframe(report.missing_values, use_container_width=True)

    st.subheader("Numerical statistics")
    if report.numerical_statistics.empty:
        st.info("No numerical columns are available.")
    else:
        st.dataframe(report.numerical_statistics, use_container_width=True)

    st.subheader("Outliers (IQR method)")
    if report.outliers.empty:
        st.info("No numerical columns are available for outlier detection.")
    else:
        st.dataframe(report.outliers, use_container_width=True)

    st.subheader("Categorical frequency distributions")
    if not report.categorical_frequencies:
        st.info("No categorical columns are available.")
    else:
        category = st.selectbox("Categorical column", list(report.categorical_frequencies), key="frequency_column")
        st.dataframe(report.categorical_frequencies[category], use_container_width=True)

    st.subheader("Correlation")
    if report.correlation.empty:
        st.info("Correlation requires at least two numerical columns.")
    else:
        st.plotly_chart(correlation_heatmap(report.correlation), use_container_width=True)


def _render_cleaning(dataset_id: str, dataframe: pd.DataFrame) -> None:
    st.write("Every operation creates a new working-copy dataset. The uploaded original and earlier versions remain unchanged.")
    operation_labels = {
        "Fill or drop missing values": "missing_values",
        "Remove duplicate rows": "remove_duplicates",
        "Convert data type": "convert_type",
        "Encode a categorical column": "encode_category",
        "Treat outliers": "treat_outliers",
        "Rename a column": "rename_column",
        "Scale numerical features": "scale_features",
    }
    display_operation = st.selectbox("Transformation", list(operation_labels), key="cleaning_operation")
    operation = operation_labels[display_operation]
    columns = [str(column) for column in dataframe.columns]

    with st.form("clean_dataset_form"):
        parameters: dict[str, object] = {}
        if operation == "missing_values":
            parameters["column"] = st.selectbox("Column", columns)
            parameters["strategy"] = st.selectbox("Strategy", ["drop_rows", "mean", "median", "mode", "constant"])
            parameters["value"] = st.text_input("Replacement value (used by constant)")
        elif operation == "convert_type":
            parameters["column"] = st.selectbox("Column", columns)
            parameters["target_type"] = st.selectbox("New type", ["numeric", "datetime", "string", "category"])
        elif operation == "encode_category":
            parameters["column"] = st.selectbox("Column", columns)
        elif operation == "treat_outliers":
            parameters["column"] = st.selectbox("Numerical column", columns)
            parameters["method"] = st.selectbox("Method", ["cap", "remove"])
        elif operation == "rename_column":
            parameters["column"] = st.selectbox("Column", columns)
            parameters["new_name"] = st.text_input("New column name")
        elif operation == "scale_features":
            parameters["columns"] = st.multiselect("Numerical columns", columns)
            parameters["method"] = st.selectbox("Method", ["standard", "minmax"])
        submitted = st.form_submit_button("Create cleaned version", type="primary")

    if submitted:
        try:
            cleaned, record = clean_dataframe(dataframe, operation, **parameters)
            version = get_registry().create_version(dataset_id, cleaned, record)
            st.success(f"Created '{version.name}' with {version.summary.rows:,} rows.")
        except DataCleanError as exc:
            st.error(str(exc))


def _render_charts(dataframe: pd.DataFrame) -> None:
    columns = [str(column) for column in dataframe.columns]
    chart_type = st.selectbox("Chart type", ["histogram", "bar", "scatter", "box", "line", "pie"])
    x = st.selectbox("X / category column", columns, key="chart_x")
    needs_y = chart_type in {"scatter", "line"} or st.checkbox("Use a Y/value column", key="chart_y_enabled")
    y = st.selectbox("Y / value column", columns, key="chart_y") if needs_y else None
    try:
        st.plotly_chart(create_figure(dataframe, chart_type, x=x, y=y), use_container_width=True)
    except VisualizationError as exc:
        st.info(str(exc))


def _render_history(dataset) -> None:
    if not dataset.transformations:
        st.info("This is an original dataset with no transformations.")
        return
    st.dataframe(
        pd.DataFrame(
            [
                {
                    "operation": record.operation,
                    "parameters": str(record.parameters),
                    "rows_before": record.rows_before,
                    "rows_after": record.rows_after,
                    "created_at": record.created_at.isoformat(),
                }
                for record in dataset.transformations
            ]
        ),
        use_container_width=True,
    )

