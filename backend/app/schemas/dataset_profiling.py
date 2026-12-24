
from uuid import UUID
from typing import Any

from pydantic import BaseModel, Field


class DatasetColumnProfile(BaseModel):
    name: str
    data_type: str

    missing_values: int = Field(ge=0)
    missing_percentage: float = Field(ge=0, le=100)

    unique_values: int = Field(ge=0)

    statistics: dict[str, Any] = Field(default_factory=dict)


class DatasetProfilingResponse(BaseModel):
    dataset_id: UUID
    file_name: str
    file_type: str

    total_rows: int = Field(ge=0)
    total_columns: int = Field(ge=0)
    duplicate_rows: int = Field(ge=0)

    columns: list[DatasetColumnProfile]
