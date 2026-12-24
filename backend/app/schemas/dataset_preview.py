
from uuid import UUID
from typing import Any

from pydantic import BaseModel, Field


class DatasetColumnInfo(BaseModel):
    name: str
    data_type: str
    missing_values: int = Field(ge=0)


class DatasetPreviewResponse(BaseModel):
    dataset_id: UUID
    file_name: str
    file_type: str

    total_rows: int = Field(ge=0)
    total_columns: int = Field(ge=0)

    columns: list[DatasetColumnInfo]

    preview: list[dict[str, Any]]
