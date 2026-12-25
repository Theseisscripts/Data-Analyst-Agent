"""Typed results for profiling and reproducible transformations."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

import pandas as pd


@dataclass(frozen=True, slots=True)
class TransformationRecord:
    """An auditable operation applied to a working dataset copy."""

    operation: str
    parameters: dict[str, Any]
    rows_before: int
    rows_after: int
    created_at: datetime


@dataclass(slots=True)
class ProfileReport:
    """Computed exploratory data analysis outputs."""

    dimensions: tuple[int, int]
    column_summary: pd.DataFrame
    missing_values: pd.DataFrame
    duplicate_rows: int
    numerical_statistics: pd.DataFrame
    correlation: pd.DataFrame
    outliers: pd.DataFrame
    categorical_frequencies: dict[str, pd.DataFrame]

