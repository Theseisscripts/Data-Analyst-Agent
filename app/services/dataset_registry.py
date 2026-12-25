"""Session-friendly registry for multiple uploaded datasets."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from uuid import uuid4

import pandas as pd

from app.models.analysis import TransformationRecord
from app.models.dataset import Dataset
from app.tools.data_loader import DataLoadError, safe_filename, summarize_dataframe


@dataclass(slots=True)
class DatasetRegistry:
    """Store datasets by identifier while keeping their original upload immutable."""

    datasets: dict[str, Dataset] = field(default_factory=dict)

    def register(
        self,
        dataframe: pd.DataFrame,
        *,
        source_filename: str,
        source_format: str,
        original_path: str,
        name: str | None = None,
    ) -> Dataset:
        """Create and retain a dataset entry from an already parsed dataframe."""
        safe_name = safe_filename(name or Path(source_filename).stem)
        dataset = Dataset.create(
            name=safe_name,
            source_filename=safe_filename(source_filename),
            source_format=source_format,
            original_path=original_path,
            dataframe=dataframe,
            summary=summarize_dataframe(dataframe),
        )
        self.datasets[dataset.dataset_id] = dataset
        return dataset

    def get(self, dataset_id: str) -> Dataset:
        """Return a registered dataset or a display-safe error."""
        try:
            return self.datasets[dataset_id]
        except KeyError as exc:
            raise DataLoadError("The selected dataset is no longer available.") from exc

    def create_version(
        self,
        parent_id: str,
        dataframe: pd.DataFrame,
        transformation: TransformationRecord,
    ) -> Dataset:
        """Create a working-copy version while preserving the source dataset."""
        parent = self.get(parent_id)
        version_number = len(parent.transformations) + 1
        dataset = Dataset.create(
            name=f"{parent.name} (v{version_number + 1})",
            source_filename=parent.source_filename,
            source_format=parent.source_format,
            original_path=parent.original_path,
            dataframe=dataframe,
            summary=summarize_dataframe(dataframe),
            parent_dataset_id=parent.dataset_id,
            transformations=parent.transformations + (transformation,),
        )
        self.datasets[dataset.dataset_id] = dataset
        return dataset

    def all(self) -> list[Dataset]:
        """Return datasets in upload order."""
        return list(self.datasets.values())


def store_original_upload(content: bytes, filename: str, uploads_dir: Path) -> Path:
    """Store an immutable original using a generated name rather than user input."""
    if not content:
        raise DataLoadError("The uploaded file is empty.")
    uploads_dir.mkdir(parents=True, exist_ok=True)
    safe_name = safe_filename(filename)
    stored_name = f"{uuid4().hex}_{safe_name}"
    path = uploads_dir / stored_name
    path.write_bytes(content)
    return path

