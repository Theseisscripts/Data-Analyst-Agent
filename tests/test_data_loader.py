"""Tests for local tabular-file ingestion."""

from __future__ import annotations

from io import BytesIO

import pandas as pd
import pytest

from app.tools.data_loader import DataLoadError, load_dataframe, safe_filename, summarize_dataframe


def test_load_csv_with_utf8_bom_and_summarise_columns() -> None:
    dataframe = load_dataframe(
        "sales.csv",
        "order_date,region,sales\n2026-01-01,North,12.5\n".encode("utf-8-sig"),
    )
    summary = summarize_dataframe(dataframe)

    assert dataframe.shape == (1, 3)
    assert [profile.kind for profile in summary.column_profiles] == [
        "datetime",
        "categorical",
        "numerical",
    ]


def test_load_rejects_unsupported_type() -> None:
    with pytest.raises(DataLoadError, match="Unsupported"):
        load_dataframe("payload.exe", b"not a file")


def test_load_rejects_empty_file() -> None:
    with pytest.raises(DataLoadError, match="empty"):
        load_dataframe("empty.csv", b"")


def test_load_rejects_invalid_json() -> None:
    with pytest.raises(DataLoadError, match="Could not read"):
        load_dataframe("broken.json", b"{not-json}")


def test_load_excel() -> None:
    buffer = BytesIO()
    pd.DataFrame({"product": ["Notebook"], "units": [2]}).to_excel(buffer, index=False)

    dataframe = load_dataframe("products.xlsx", buffer.getvalue())
    assert dataframe.to_dict("records") == [{"product": "Notebook", "units": 2}]


def test_load_parquet() -> None:
    buffer = BytesIO()
    pd.DataFrame({"region": ["North"], "sales": [12.5]}).to_parquet(buffer, index=False)

    dataframe = load_dataframe("regional_sales.parquet", buffer.getvalue())
    assert dataframe.to_dict("records") == [{"region": "North", "sales": 12.5}]


def test_safe_filename_removes_path_components() -> None:
    assert safe_filename("../../Quarterly report?.csv") == "Quarterly report_.csv"


def test_summary_handles_boolean_columns() -> None:
    summary = summarize_dataframe(pd.DataFrame({"enabled": [True, False]}))
    assert summary.column_profiles[0].kind == "boolean"
