"""Safe local-file loaders and dataframe schema inspection."""

from __future__ import annotations

from io import BytesIO
import logging
from pathlib import Path
import re
from typing import Callable

import pandas as pd
from pandas.api.types import (
    is_bool_dtype,
    is_datetime64_any_dtype,
    is_numeric_dtype,
)

from app.models.dataset import ColumnProfile, DatasetSummary

logger = logging.getLogger(__name__)

SUPPORTED_EXTENSIONS = frozenset({".csv", ".xlsx", ".json", ".parquet", ".html", ".htm"})
TEXT_ENCODINGS = ("utf-8-sig", "utf-8", "cp1252", "latin-1")


class DataLoadError(ValueError):
    """A user-safe error raised when an uploaded file cannot be loaded."""


def safe_filename(filename: str) -> str:
    """Return a filename safe to place directly inside the uploads directory."""
    basename = Path(filename).name
    cleaned = re.sub(r"[^A-Za-z0-9._ -]", "_", basename).strip(" .")
    if not cleaned:
        raise DataLoadError("Please provide a file with a valid filename.")
    return cleaned[:180]


def get_extension(filename: str) -> str:
    """Return and validate the lowercase file extension."""
    extension = Path(safe_filename(filename)).suffix.lower()
    if extension not in SUPPORTED_EXTENSIONS:
        allowed = ", ".join(sorted(SUPPORTED_EXTENSIONS))
        raise DataLoadError(f"Unsupported file type. Choose one of: {allowed}.")
    return extension


def load_dataframe(filename: str, content: bytes) -> pd.DataFrame:
    """Load one supported file format from bytes into a dataframe.

    The caller is responsible for enforcing upload-size policy before calling.
    """
    if not content:
        raise DataLoadError("The uploaded file is empty.")
    extension = get_extension(filename)
    loaders: dict[str, Callable[[bytes], pd.DataFrame]] = {
        ".csv": _load_csv,
        ".xlsx": _load_excel,
        ".json": _load_json,
        ".parquet": _load_parquet,
    }
    if extension in {".html", ".htm"}:
        raise DataLoadError("HTML files contain selectable content and tables. Use the HTML Extractor page.")
    try:
        dataframe = loaders[extension](content)
    except DataLoadError:
        raise
    except Exception as exc:
        logger.info("Could not parse uploaded %s file: %s", extension, type(exc).__name__)
        raise DataLoadError(
            f"Could not read this {extension.upper().lstrip('.')} file. "
            "Check that it is valid and uses a supported structure."
        ) from exc

    if not isinstance(dataframe, pd.DataFrame):
        raise DataLoadError("The file did not produce a tabular dataset.")
    if dataframe.columns.duplicated().any():
        dataframe = dataframe.copy()
        dataframe.columns = _deduplicate_column_names(dataframe.columns)
    return dataframe


def summarize_dataframe(dataframe: pd.DataFrame) -> DatasetSummary:
    """Calculate display-safe dimensions and column classifications."""
    profiles: list[ColumnProfile] = []
    for column in dataframe.columns:
        series = dataframe[column]
        profiles.append(
            ColumnProfile(
                name=str(column),
                dtype=str(series.dtype),
                kind=_column_kind(series),
                missing_values=int(series.isna().sum()),
                unique_values=int(
                    series.dropna()
                    .map(lambda x: repr(x))
                    .nunique()
                    ),
            )
        )
    return DatasetSummary(
        rows=int(dataframe.shape[0]),
        columns=int(dataframe.shape[1]),
        column_profiles=tuple(profiles),
    )


def _load_csv(content: bytes) -> pd.DataFrame:
    errors: list[str] = []
    for encoding in TEXT_ENCODINGS:
        try:
            return pd.read_csv(BytesIO(content), encoding=encoding, on_bad_lines="error")
        except UnicodeDecodeError as exc:
            errors.append(str(exc))
        except pd.errors.ParserError as exc:
            raise DataLoadError(
                "This CSV appears malformed. Check delimiters, quoting, and row structure."
            ) from exc
    raise DataLoadError("Could not determine the CSV text encoding.")


def _load_excel(content: bytes) -> pd.DataFrame:
    return pd.read_excel(BytesIO(content), sheet_name=0)


def _load_json(content: bytes) -> pd.DataFrame:
    return pd.read_json(BytesIO(content))


def _load_parquet(content: bytes) -> pd.DataFrame:
    return pd.read_parquet(BytesIO(content))


def _deduplicate_column_names(columns: pd.Index) -> list[str]:
    """Make duplicate headings unique without losing their original base name."""
    seen: dict[str, int] = {}
    result: list[str] = []
    for raw_column in columns:
        name = str(raw_column)
        count = seen.get(name, 0)
        seen[name] = count + 1
        result.append(name if count == 0 else f"{name}_{count}")
    return result


def _column_kind(series: pd.Series) -> str:
    if is_bool_dtype(series):
        return "boolean"
    if is_datetime64_any_dtype(series):
        return "datetime"
    if is_numeric_dtype(series):
        return "numerical"
    if _looks_like_datetime(series):
        return "datetime"
    return "categorical"


def _looks_like_datetime(series: pd.Series) -> bool:
    """Conservatively recognise date-like text columns without changing their values."""
    name = str(series.name).lower()
    if not any(token in name for token in ("date", "time", "timestamp", "year")):
        return False
    non_null = series.dropna()
    if non_null.empty:
        return False
    sample = non_null.astype(str).head(100)
    parsed = pd.to_datetime(sample, errors="coerce")
    return float(parsed.notna().mean()) >= 0.9

