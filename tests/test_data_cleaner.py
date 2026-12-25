"""Tests for immutable working-copy cleaning operations."""

from __future__ import annotations

import pandas as pd
import pytest

from app.tools.data_cleaner import DataCleanError, clean_dataframe


def test_missing_value_fill_does_not_mutate_source() -> None:
    source = pd.DataFrame({"sales": [10.0, None, 30.0]})
    cleaned, record = clean_dataframe(source, "missing_values", column="sales", strategy="mean")

    assert source["sales"].isna().sum() == 1
    assert cleaned["sales"].tolist() == [10.0, 20.0, 30.0]
    assert record.rows_before == record.rows_after == 3


def test_duplicate_removal_and_outlier_capping() -> None:
    source = pd.DataFrame({"sales": [1, 1, 2, 100]})
    deduplicated, duplicate_record = clean_dataframe(source, "remove_duplicates")
    capped, outlier_record = clean_dataframe(source, "treat_outliers", column="sales", method="cap")

    assert len(deduplicated) == 3
    assert duplicate_record.rows_after == 3
    assert capped["sales"].max() < 100
    assert outlier_record.operation == "treat_outliers"


def test_conversion_encoding_rename_and_scaling() -> None:
    source = pd.DataFrame({"amount": ["1", "2"], "region": ["North", "South"]})
    numeric, _ = clean_dataframe(source, "convert_type", column="amount", target_type="numeric")
    encoded, _ = clean_dataframe(numeric, "encode_category", column="region")
    renamed, _ = clean_dataframe(encoded, "rename_column", column="amount", new_name="sales")
    scaled, _ = clean_dataframe(renamed, "scale_features", columns=["sales"], method="minmax")

    assert str(numeric["amount"].dtype).startswith("int")
    assert "region_code" in encoded
    assert "sales" in renamed
    assert scaled["sales"].tolist() == [0.0, 1.0]


def test_cleaner_rejects_invalid_requests() -> None:
    source = pd.DataFrame({"region": ["North", None]})
    with pytest.raises(DataCleanError, match="numerical"):
        clean_dataframe(source, "missing_values", column="region", strategy="mean")
    with pytest.raises(DataCleanError, match="Unknown"):
        clean_dataframe(source, "unknown")

