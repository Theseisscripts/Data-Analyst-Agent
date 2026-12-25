"""Tests for deterministic EDA calculations."""

from __future__ import annotations

import pandas as pd

from app.tools.data_profiler import profile_dataframe


def test_profile_reports_quality_statistics_correlations_and_outliers() -> None:
    dataframe = pd.DataFrame(
        {
            "sales": [10.0, 12.0, 11.0, 100.0, None],
            "units": [1, 2, 3, 4, 4],
            "region": ["North", "North", "South", "South", None],
        }
    )
    report = profile_dataframe(dataframe)

    assert report.dimensions == (5, 3)
    assert report.column_summary.loc[report.column_summary["column"] == "sales", "missing"].item() == 1
    assert report.numerical_statistics.loc[report.numerical_statistics["column"] == "units", "median"].item() == 3
    assert report.correlation.shape == (2, 2)
    assert report.outliers.loc[report.outliers["column"] == "sales", "outlier_count"].item() == 1
    assert report.categorical_frequencies["region"].iloc[0].to_dict() == {"value": "North", "count": 2}


def test_profile_handles_data_without_numeric_columns() -> None:
    report = profile_dataframe(pd.DataFrame({"city": ["Pune", "Delhi"]}))

    assert report.numerical_statistics.empty
    assert report.correlation.empty
    assert report.outliers.empty

