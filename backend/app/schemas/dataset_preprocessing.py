
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

MissingValueStrategy = Literal[
    "mean",
    "median",
    "most_frequent",
    "constant",
    "drop_rows",
]

EncodingStrategy = Literal[
    "one_hot",
    "ordinal",
]

ScalingStrategy = Literal[
    "standard",
    "minmax",
]

OutlierStrategy = Literal[
    "iqr_cap",
    "iqr_remove",
]


class MissingValueConfig(BaseModel):
    strategy: MissingValueStrategy
    fill_value: Any = None

    @model_validator(mode="after")
    def validate_fill_value(self):
        if self.strategy == "constant" and self.fill_value is None:
            raise ValueError(
                "fill_value is required for constant imputation"
            )

        if self.strategy != "constant" and self.fill_value is not None:
            raise ValueError(
                "fill_value is only allowed for constant imputation"
            )

        return self


class EncodingConfig(BaseModel):
    strategy: EncodingStrategy
    categories: dict[str, int] | None = None

    @model_validator(mode="after")
    def validate_categories(self):
        if self.strategy == "ordinal" and not self.categories:
            raise ValueError(
                "categories mapping is required for ordinal encoding"
            )

        if self.strategy == "one_hot" and self.categories is not None:
            raise ValueError(
                "categories mapping is only allowed for ordinal encoding"
            )

        return self


class PreprocessingRequest(BaseModel):
    mode: Literal["manual", "automatic"] = "manual"

    target_column: str | None = None

    missing_values: dict[str, MissingValueConfig] = Field(
        default_factory=dict
    )

    remove_duplicates: bool = False

    encoding: dict[str, EncodingConfig] = Field(
        default_factory=dict
    )

    scaling: dict[str, ScalingStrategy] = Field(
        default_factory=dict
    )

    outlier_handling: dict[str, OutlierStrategy] = Field(
        default_factory=dict
    )

    drop_columns: list[str] = Field(
        default_factory=list
    )

    @model_validator(mode="after")
    def validate_configuration(self):
        if len(self.drop_columns) != len(set(self.drop_columns)):
            raise ValueError(
                "Duplicate column names are not allowed in drop_columns"
            )

        if any(not column.strip() for column in self.drop_columns):
            raise ValueError(
                "Column names in drop_columns cannot be empty"
            )

        if self.target_column is not None:
            if not self.target_column.strip():
                raise ValueError(
                    "Target column cannot be empty"
                )

            configured_columns = (
                set(self.missing_values)
                | set(self.encoding)
                | set(self.scaling)
                | set(self.outlier_handling)
                | set(self.drop_columns)
            )

            if self.target_column in configured_columns:
                raise ValueError(
                    "Target column cannot be modified or removed"
                )

        return self


class PreprocessingRecommendationResponse(BaseModel):
    dataset_id: UUID

    numerical_columns: list[str] = Field(default_factory=list)
    categorical_columns: list[str] = Field(default_factory=list)

    recommended_config: PreprocessingRequest

    warnings: list[str] = Field(default_factory=list)


class DatasetVersionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    dataset_id: UUID

    version_number: int = Field(gt=0)

    file_size: int = Field(gt=0)

    row_count: int | None = Field(default=None, ge=0)
    column_count: int = Field(gt=0)

    schema_info: dict[str, Any] | None = None
    target_column: str | None = None
