"""Reproducible dataframe transformations that never mutate their input."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal

import pandas as pd

from app.models.analysis import TransformationRecord


class DataCleanError(ValueError):
    """A user-safe error raised for invalid cleaning requests."""


def clean_dataframe(dataframe: pd.DataFrame, operation: str, **parameters: Any) -> tuple[pd.DataFrame, TransformationRecord]:
    """Apply one validated operation to a deep working copy and create an audit record."""
    working = dataframe.copy(deep=True)
    rows_before = len(working)

    handlers = {
        "missing_values": _handle_missing_values,
        "remove_duplicates": _remove_duplicates,
        "convert_type": _convert_type,
        "encode_category": _encode_category,
        "treat_outliers": _treat_outliers,
        "rename_column": _rename_column,
        "scale_features": _scale_features,
    }
    try:
        handler = handlers[operation]
    except KeyError as exc:
        raise DataCleanError("Unknown cleaning operation.") from exc
    try:
        cleaned = handler(working, **parameters)
    except DataCleanError:
        raise
    except (TypeError, ValueError, KeyError) as exc:
        raise DataCleanError("The requested transformation could not be applied to this dataset.") from exc
    record = TransformationRecord(
        operation=operation,
        parameters=parameters,
        rows_before=rows_before,
        rows_after=len(cleaned),
        created_at=datetime.now(timezone.utc),
    )
    return cleaned, record


def _handle_missing_values(
    dataframe: pd.DataFrame,
    *,
    column: str,
    strategy: Literal["drop_rows", "mean", "median", "mode", "constant"],
    value: str | None = None,
) -> pd.DataFrame:
    series = _require_column(dataframe, column)
    if strategy == "drop_rows":
        return dataframe.dropna(subset=[column]).reset_index(drop=True)
    if strategy in {"mean", "median"}:
        if not pd.api.types.is_numeric_dtype(series):
            raise DataCleanError(f"{strategy.title()} filling requires a numerical column.")
        fill_value = series.mean() if strategy == "mean" else series.median()
    elif strategy == "mode":
        modes = series.mode(dropna=True)
        if modes.empty:
            raise DataCleanError("Mode filling requires at least one non-missing value.")
        fill_value = modes.iloc[0]
    elif strategy == "constant":
        if value is None:
            raise DataCleanError("Provide a replacement value for constant filling.")
        fill_value = value
    else:
        raise DataCleanError("Choose a valid missing-value strategy.")
    dataframe[column] = series.fillna(fill_value)
    return dataframe


def _remove_duplicates(dataframe: pd.DataFrame, **_: Any) -> pd.DataFrame:
    return dataframe.drop_duplicates().reset_index(drop=True)


def _convert_type(dataframe: pd.DataFrame, *, column: str, target_type: str) -> pd.DataFrame:
    series = _require_column(dataframe, column)
    if target_type == "numeric":
        dataframe[column] = pd.to_numeric(series, errors="raise")
    elif target_type == "datetime":
        dataframe[column] = pd.to_datetime(series, errors="raise")
    elif target_type == "string":
        dataframe[column] = series.astype("string")
    elif target_type == "category":
        dataframe[column] = series.astype("category")
    else:
        raise DataCleanError("Choose numeric, datetime, string, or category conversion.")
    return dataframe


def _encode_category(dataframe: pd.DataFrame, *, column: str) -> pd.DataFrame:
    series = _require_column(dataframe, column)
    if pd.api.types.is_numeric_dtype(series):
        raise DataCleanError("Categorical encoding requires a non-numerical column.")
    dataframe[f"{column}_code"] = pd.Categorical(series).codes
    return dataframe


def _treat_outliers(
    dataframe: pd.DataFrame,
    *,
    column: str,
    method: Literal["cap", "remove"],
) -> pd.DataFrame:
    series = _require_column(dataframe, column)
    if not pd.api.types.is_numeric_dtype(series):
        raise DataCleanError("Outlier treatment requires a numerical column.")
    q1, q3 = series.quantile([0.25, 0.75])
    iqr = q3 - q1
    lower, upper = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    if method == "cap":
        dataframe[column] = series.clip(lower=lower, upper=upper)
    elif method == "remove":
        dataframe = dataframe.loc[series.between(lower, upper) | series.isna()].reset_index(drop=True)
    else:
        raise DataCleanError("Choose either cap or remove for outlier treatment.")
    return dataframe


def _rename_column(dataframe: pd.DataFrame, *, column: str, new_name: str) -> pd.DataFrame:
    _require_column(dataframe, column)
    cleaned_name = new_name.strip()
    if not cleaned_name or cleaned_name in dataframe.columns:
        raise DataCleanError("Provide a unique, non-empty new column name.")
    return dataframe.rename(columns={column: cleaned_name})


def _scale_features(
    dataframe: pd.DataFrame,
    *,
    columns: list[str],
    method: Literal["standard", "minmax"],
) -> pd.DataFrame:
    if not columns:
        raise DataCleanError("Select at least one numerical column to scale.")
    for column in columns:
        series = _require_column(dataframe, column)
        if not pd.api.types.is_numeric_dtype(series):
            raise DataCleanError("Feature scaling requires numerical columns.")
        if series.isna().any():
            raise DataCleanError("Handle missing values before scaling selected columns.")
    values = dataframe[columns].astype(float)
    if method == "standard":
        means = values.mean(axis=0)
        scales = values.std(axis=0, ddof=0).replace(0, 1)
        dataframe[columns] = (values - means) / scales
    elif method == "minmax":
        minima = values.min(axis=0)
        ranges = (values.max(axis=0) - minima).replace(0, 1)
        dataframe[columns] = (values - minima) / ranges
    else:
        raise DataCleanError("Choose standard or minmax scaling.")
    return dataframe


def _require_column(dataframe: pd.DataFrame, column: str) -> pd.Series:
    try:
        return dataframe[column]
    except KeyError as exc:
        raise DataCleanError(f"Column '{column}' does not exist.") from exc

