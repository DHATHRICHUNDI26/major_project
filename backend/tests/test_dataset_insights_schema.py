
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.schemas.dataset_insights import DatasetInsightsResponse


def get_valid_insights_data():
    return {
        "dataset_id": str(uuid4()),
        "file_name": "customers.csv",
        "file_type": "csv",
        "dataset_summary": {
            "total_rows": 100,
            "total_columns": 3,
            "numerical_columns": 1,
            "categorical_columns": 1,
            "boolean_columns": 1,
            "datetime_columns": 0,
        },
        "quality_score": {
            "score": 90.0,
            "grade": "Excellent",
            "factors": {
                "missing_values": 95.0,
                "duplicate_rows": 90.0,
                "constant_columns": 100.0,
                "high_cardinality": 80.0,
            },
        },
        "column_insights": {
            "numerical": [],
            "categorical": [],
            "boolean": [],
            "datetime": [],
            "high_cardinality": [],
            "constant_columns": [],
            "all_null_columns": [],
        },
        "correlation_insights": {
            "threshold": 0.85,
            "highly_correlated_pairs": [],
        },
        "ml_suitability": {
            "suitable": None,
            "assessment": "requires_preprocessing",
            "warnings": ["Some missing values were detected."],
            "recommendations": ["Handle missing values."],
        },
    }


def test_dataset_insights_response_valid():
    data = get_valid_insights_data()

    response = DatasetInsightsResponse.model_validate(data)

    assert response.file_name == "customers.csv"
    assert response.dataset_summary.total_rows == 100
    assert response.quality_score.score == 90.0
    assert response.ml_suitability.suitable is None


def test_dataset_insights_response_accepts_empty_insight_lists():
    data = get_valid_insights_data()

    response = DatasetInsightsResponse.model_validate(data)

    assert response.column_insights.numerical == []
    assert response.column_insights.high_cardinality == []
    assert response.correlation_insights.highly_correlated_pairs == []


def test_dataset_insights_response_rejects_invalid_quality_score():
    data = get_valid_insights_data()
    data["quality_score"]["score"] = 120.0

    with pytest.raises(ValidationError):
        DatasetInsightsResponse.model_validate(data)


def test_dataset_insights_response_rejects_invalid_grade():
    data = get_valid_insights_data()
    data["quality_score"]["grade"] = "Outstanding"

    with pytest.raises(ValidationError):
        DatasetInsightsResponse.model_validate(data)


def test_dataset_insights_response_rejects_invalid_correlation():
    data = get_valid_insights_data()
    data["correlation_insights"]["highly_correlated_pairs"] = [
        {
            "column_1": "age",
            "column_2": "salary",
            "correlation": 1.5,
        }
    ]

    with pytest.raises(ValidationError):
        DatasetInsightsResponse.model_validate(data)


def test_dataset_insights_response_rejects_invalid_unique_ratio():
    data = get_valid_insights_data()
    data["column_insights"]["numerical"] = [
        {
            "name": "age",
            "data_type": "int64",
            "column_type": "numerical",
            "total_values": 100,
            "unique_values": 50,
            "missing_values": 0,
            "missing_percentage": 0,
            "unique_ratio": 1.5,
        }
    ]

    with pytest.raises(ValidationError):
        DatasetInsightsResponse.model_validate(data)


def test_dataset_insights_response_rejects_negative_row_count():
    data = get_valid_insights_data()
    data["dataset_summary"]["total_rows"] = -1

    with pytest.raises(ValidationError):
        DatasetInsightsResponse.model_validate(data)
