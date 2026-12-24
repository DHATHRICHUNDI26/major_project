
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field


class DatasetInsightsSummary(BaseModel):
    total_rows: int = Field(ge=0)
    total_columns: int = Field(ge=0)

    numerical_columns: int = Field(ge=0)
    categorical_columns: int = Field(ge=0)
    boolean_columns: int = Field(ge=0)
    datetime_columns: int = Field(ge=0)


class DatasetQualityFactors(BaseModel):
    missing_values: float = Field(ge=0, le=100)
    duplicate_rows: float = Field(ge=0, le=100)
    constant_columns: float = Field(ge=0, le=100)
    high_cardinality: float = Field(ge=0, le=100)


class DatasetQualityScore(BaseModel):
    score: float = Field(ge=0, le=100)

    grade: Literal[
        "Excellent",
        "Good",
        "Fair",
        "Poor",
        "Very Poor",
    ]

    factors: DatasetQualityFactors


class DatasetColumnInsight(BaseModel):
    name: str
    data_type: str
    column_type: str

    total_values: int = Field(ge=0)
    unique_values: int = Field(ge=0)
    missing_values: int = Field(ge=0)

    missing_percentage: float = Field(ge=0, le=100)
    unique_ratio: float = Field(ge=0, le=1)

    is_potential_identifier: bool = False


class DatasetColumnInsights(BaseModel):
    numerical: list[DatasetColumnInsight] = Field(
        default_factory=list
    )

    categorical: list[DatasetColumnInsight] = Field(
        default_factory=list
    )

    boolean: list[DatasetColumnInsight] = Field(
        default_factory=list
    )

    datetime: list[DatasetColumnInsight] = Field(
        default_factory=list
    )

    high_cardinality: list[DatasetColumnInsight] = Field(
        default_factory=list
    )

    constant_columns: list[DatasetColumnInsight] = Field(
        default_factory=list
    )

    all_null_columns: list[DatasetColumnInsight] = Field(
        default_factory=list
    )


class DatasetCorrelationPair(BaseModel):
    column_1: str
    column_2: str

    correlation: float = Field(ge=-1, le=1)


class DatasetCorrelationInsights(BaseModel):
    threshold: float = Field(ge=0, le=1)

    highly_correlated_pairs: list[DatasetCorrelationPair] = Field(
        default_factory=list
    )


class DatasetMLSuitability(BaseModel):
    suitable: bool | None = None

    assessment: str

    warnings: list[str] = Field(default_factory=list)

    recommendations: list[str] = Field(default_factory=list)


class DatasetInsightsResponse(BaseModel):
    dataset_id: UUID
    file_name: str
    file_type: str

    dataset_summary: DatasetInsightsSummary

    quality_score: DatasetQualityScore

    column_insights: DatasetColumnInsights

    correlation_insights: DatasetCorrelationInsights

    ml_suitability: DatasetMLSuitability
