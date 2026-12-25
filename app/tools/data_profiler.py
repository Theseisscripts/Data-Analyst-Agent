"""Deterministic exploratory data analysis using Pandas and NumPy."""

from __future__ import annotations

import numpy as np
import pandas as pd
from pandas.api.types import is_numeric_dtype

from app.models.analysis import ProfileReport
from app.tools.data_loader import summarize_dataframe


def profile_dataframe(dataframe: pd.DataFrame) -> ProfileReport:
    """Compute a robust EDA profile without mutating the input dataframe."""
    summary = summarize_dataframe(dataframe)
    column_summary = pd.DataFrame(
        [
            {
                "column": item.name,
                "dtype": item.dtype,
                "kind": item.kind,
                "missing": item.missing_values,
                "missing_percent": round((item.missing_values / len(dataframe) * 100), 2)
                if len(dataframe)
                else 0.0,
                "unique": item.unique_values,
            }
            for item in summary.column_profiles
        ]
    )
    missing = pd.DataFrame(
        {
            "missing": dataframe.isna().sum(),
            "missing_percent": (dataframe.isna().mean() * 100).round(2),
        }
    ).rename_axis("column").reset_index()
    numerical = dataframe.select_dtypes(include=np.number)
    numerical_statistics = _numerical_statistics(numerical)
    correlation = numerical.corr(numeric_only=True) if numerical.shape[1] >= 2 else pd.DataFrame()
    outliers = _outlier_summary(numerical)
    categorical = _categorical_frequencies(dataframe)

    return ProfileReport(
        dimensions=(int(dataframe.shape[0]), int(dataframe.shape[1])),
        column_summary=column_summary,
        missing_values=missing,
        duplicate_rows=int(
            dataframe.apply(
                lambda col: col.map(repr)
            ).duplicated().sum()
        ),
        numerical_statistics=numerical_statistics,
        correlation=correlation,
        outliers=outliers,
        categorical_frequencies=categorical,
    )


def _numerical_statistics(dataframe: pd.DataFrame) -> pd.DataFrame:
    if dataframe.empty or dataframe.shape[1] == 0:
        return pd.DataFrame(
            columns=["column", "count", "mean", "median", "mode", "std", "min", "q1", "q3", "max"]
        )
    rows: list[dict[str, object]] = []
    for column in dataframe.columns:
        series = dataframe[column].dropna()
        modes = series.mode()
        rows.append(
            {
                "column": str(column),
                "count": int(series.count()),
                "mean": series.mean(),
                "median": series.median(),
                "mode": modes.iloc[0] if not modes.empty else np.nan,
                "std": series.std(),
                "min": series.min(),
                "q1": series.quantile(0.25),
                "q3": series.quantile(0.75),
                "max": series.max(),
            }
        )
    return pd.DataFrame(rows)


def _outlier_summary(dataframe: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    for column in dataframe.columns:
        series = dataframe[column].dropna()
        if series.empty:
            continue
        q1, q3 = series.quantile([0.25, 0.75])
        iqr = q3 - q1
        lower, upper = q1 - 1.5 * iqr, q3 + 1.5 * iqr
        count = int(((series < lower) | (series > upper)).sum())
        rows.append(
            {
                "column": str(column),
                "lower_bound": lower,
                "upper_bound": upper,
                "outlier_count": count,
                "outlier_percent": round(count / len(series) * 100, 2),
            }
        )
    return pd.DataFrame(rows)


def _categorical_frequencies(dataframe: pd.DataFrame, limit: int = 30) -> dict[str, pd.DataFrame]:
    frequencies: dict[str, pd.DataFrame] = {}
    for column in dataframe.columns:
        if is_numeric_dtype(dataframe[column]):
            continue
        counts = dataframe[column].fillna("<missing>").astype(str).value_counts(dropna=False).head(limit)
        frequencies[str(column)] = counts.rename_axis("value").reset_index(name="count")
    return frequencies

