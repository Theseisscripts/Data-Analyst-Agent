"""Dataset and HTML extraction models."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Literal
from uuid import uuid4

import pandas as pd

from app.models.analysis import TransformationRecord

ColumnKind = Literal["numerical", "categorical", "datetime", "boolean"]


@dataclass(frozen=True, slots=True)
class ColumnProfile:
    """A display-safe description of a dataframe column."""

    name: str
    dtype: str
    kind: ColumnKind
    missing_values: int
    unique_values: int


@dataclass(frozen=True, slots=True)
class DatasetSummary:
    """Lightweight dataframe metadata for the user interface."""

    rows: int
    columns: int
    column_profiles: tuple[ColumnProfile, ...]


@dataclass(slots=True)
class Dataset:
    """An in-memory working dataset with immutable-upload provenance."""

    dataset_id: str
    name: str
    source_filename: str
    source_format: str
    original_path: str
    dataframe: pd.DataFrame
    summary: DatasetSummary
    parent_dataset_id: str | None = None
    transformations: tuple[TransformationRecord, ...] = ()
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    @classmethod
    def create(
        cls,
        name: str,
        source_filename: str,
        source_format: str,
        original_path: str,
        dataframe: pd.DataFrame,
        summary: DatasetSummary,
        parent_dataset_id: str | None = None,
        transformations: tuple[TransformationRecord, ...] = (),
    ) -> "Dataset":
        return cls(
            dataset_id=str(uuid4()),
            name=name,
            source_filename=source_filename,
            source_format=source_format,
            original_path=original_path,
            dataframe=dataframe.copy(deep=True),
            summary=summary,
            parent_dataset_id=parent_dataset_id,
            transformations=transformations,
        )


@dataclass(frozen=True, slots=True)
class HtmlDocument:
    """Structured, non-tabular content extracted from a local HTML document."""

    title: str | None
    metadata: dict[str, str]
    headings: tuple[str, ...]
    paragraphs: tuple[str, ...]
    links: tuple[tuple[str, str], ...]
    lists: tuple[tuple[str, ...], ...]


@dataclass(slots=True)
class HtmlTable:
    """A table extracted from a local HTML document."""

    index: int
    label: str
    dataframe: pd.DataFrame


@dataclass(slots=True)
class HtmlExtraction:
    """All selected extraction candidates from one HTML document."""

    document: HtmlDocument
    tables: list[HtmlTable]

