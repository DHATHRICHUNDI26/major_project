
from typing import Annotated, Any
from uuid import UUID

from pydantic import BaseModel, Field


class HistogramBin(BaseModel):
    bin_start: float
    bin_end: float
    count: int = Field(ge=0)


class NumericalDistribution(BaseModel):
    column_name: str
    total_values: int = Field(ge=0)
    bins: list[HistogramBin] = Field(default_factory=list)


class CategoryFrequency(BaseModel):
    label: str
    count: int = Field(ge=0)


class CategoricalDistribution(BaseModel):
    column_name: str
    total_values: int = Field(ge=0)
    categories: list[CategoryFrequency] = Field(
        default_factory=list
    )
    other_count: int = Field(ge=0, default=0)


class MissingValueVisualization(BaseModel):
    column_name: str
    total_values: int = Field(ge=0)
    missing_values: int = Field(ge=0)
    available_values: int = Field(ge=0)
    missing_percentage: float = Field(ge=0, le=100)


class CorrelationHeatmap(BaseModel):
    columns: list[str] = Field(default_factory=list)

    matrix: list[
        list[Annotated[float | None, Field(ge=-1, le=1)]]
    ] = Field(default_factory=list)


class BoxPlotStatistics(BaseModel):
    column_name: str

    minimum: float
    first_quartile: float
    median: float
    third_quartile: float
    maximum: float

    lower_whisker: float
    upper_whisker: float

    outliers: list[float] = Field(default_factory=list)


class DatasetVisualizationResponse(BaseModel):
    dataset_id: UUID
    file_name: str
    file_type: str

    total_rows: int = Field(ge=0)
    total_columns: int = Field(ge=0)

    numerical_distributions: list[NumericalDistribution] = Field(
        default_factory=list
    )

    categorical_distributions: list[CategoricalDistribution] = Field(
        default_factory=list
    )

    missing_values: list[MissingValueVisualization] = Field(
        default_factory=list
    )

    correlation_heatmap: CorrelationHeatmap

    box_plots: list[BoxPlotStatistics] = Field(
        default_factory=list
    )
