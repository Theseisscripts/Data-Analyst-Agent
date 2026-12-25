"""Tests for dataset registration and immutable upload storage."""

from __future__ import annotations

import pandas as pd
import pytest

from app.models.analysis import TransformationRecord
from app.services.dataset_registry import DatasetRegistry, store_original_upload
from app.tools.data_loader import DataLoadError


def test_registry_retains_multiple_datasets_with_summaries() -> None:
    registry = DatasetRegistry()
    first = registry.register(
        pd.DataFrame({"sales": [10, 20]}),
        source_filename="sales.csv",
        source_format="csv",
        original_path="data/uploads/source_sales.csv",
    )
    second = registry.register(
        pd.DataFrame({"region": ["North"]}),
        source_filename="regions.json",
        source_format="json",
        original_path="data/uploads/source_regions.json",
    )

    assert [item.dataset_id for item in registry.all()] == [first.dataset_id, second.dataset_id]
    assert registry.get(first.dataset_id).summary.rows == 2


def test_store_original_uses_generated_safe_filename(tmp_path) -> None:
    path = store_original_upload(b"source-data", "../../sales?.csv", tmp_path)

    assert path.parent == tmp_path
    assert path.read_bytes() == b"source-data"
    assert path.name.endswith("_sales_.csv")


def test_registry_rejects_unknown_id() -> None:
    with pytest.raises(DataLoadError, match="no longer available"):
        DatasetRegistry().get("missing")


def test_registry_creates_a_version_without_changing_original() -> None:
    registry = DatasetRegistry()
    original = registry.register(
        pd.DataFrame({"sales": [10, None]}),
        source_filename="sales.csv",
        source_format="csv",
        original_path="data/uploads/source_sales.csv",
    )
    transformed = pd.DataFrame({"sales": [10, 0]})
    record = TransformationRecord(
        operation="missing_values",
        parameters={"column": "sales", "strategy": "constant"},
        rows_before=2,
        rows_after=2,
        created_at=pd.Timestamp("2026-01-01", tz="UTC").to_pydatetime(),
    )
    version = registry.create_version(original.dataset_id, transformed, record)

    assert original.dataframe["sales"].isna().sum() == 1
    assert version.dataframe["sales"].tolist() == [10, 0]
    assert version.parent_dataset_id == original.dataset_id
    assert version.transformations == (record,)
