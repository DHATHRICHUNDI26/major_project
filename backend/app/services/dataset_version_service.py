
from pathlib import Path
from typing import Any
from uuid import UUID

import pandas as pd
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.models.dataset import Dataset
from app.models.dataset_version import DatasetVersion
from app.services import file_service


def create_dataset_version(
    db: Session,
    dataset: Dataset,
    user_id: UUID,
    dataframe: pd.DataFrame,
    file_type: str,
    target_column: str | None,
    preprocessing_metadata: dict[str, Any],
    preprocessing_config: dict[str, Any],
) -> DatasetVersion:
    """
    Save a processed dataset and create its version record.

    The original dataset is never modified.
    Version numbers are assigned sequentially.
    """

    # 1. Lock and verify the parent dataset.
    locked_dataset = (
        db.query(Dataset)
        .filter(
            Dataset.id == dataset.id,
            Dataset.user_id == user_id,
        )
        .with_for_update()
        .first()
    )

    if locked_dataset is None:
        raise ValueError("Dataset not found")

    # 2. Determine the next version number.
    latest_version = (
        db.query(DatasetVersion)
        .filter(
            DatasetVersion.dataset_id == locked_dataset.id,
            DatasetVersion.uploaded_by == user_id,
        )
        .order_by(
            desc(DatasetVersion.version_number)
        )
        .first()
    )

    next_version_number = (
        latest_version.version_number + 1
        if latest_version
        else 1
    )

    # 3. Save the processed file separately.
    saved_file_path = None

    try:
        saved_file_path, file_size = (
            file_service.save_processed_dataset(
                dataframe=dataframe,
                user_id=user_id,
                file_type=file_type,
            )
        )

        # 4. Prepare version metadata.
        schema_info = {
            "file_name": Path(saved_file_path).name,
            "file_type": file_type.lower().strip().lstrip("."),
            "preprocessing_config": preprocessing_config,
            "preprocessing_summary": preprocessing_metadata,
        }

        # 5. Create the version record.
        version = DatasetVersion(
            dataset_id=locked_dataset.id,
            version_number=next_version_number,
            file_path=saved_file_path,
            file_size=file_size,
            row_count=len(dataframe),
            column_count=len(dataframe.columns),
            schema_info=schema_info,
            target_column=target_column,
            uploaded_by=user_id,
        )

        db.add(version)
        db.commit()
        db.refresh(version)

        return version

    except Exception:
        db.rollback()

        # Remove the processed file if database creation fails.
        if saved_file_path:
            try:
                file_service.delete_uploaded_file(
                    file_path=saved_file_path,
                    user_id=user_id,
                )
            except (OSError, ValueError):
                pass

        raise
