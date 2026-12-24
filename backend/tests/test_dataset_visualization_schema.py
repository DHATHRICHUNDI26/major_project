
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.schemas.dataset_visualization import (
    DatasetVisualizationResponse,
)


def get_valid_visualization_data():
    return {
        "dataset_id": str(uuid4()),
        "file_name": "customers.csv",
        "file_type": "csv",
        "total_rows": 100,
        "total_columns": 3,
        "numerical_distributions": [
            {
                "column_name": "age",
                "total_values": 100,
                "bins": [
                    {
                        "bin_start": 18,
                        "bin_end": 30,
                        "count": 40,
                    },
                    {
                        "bin_start": 30,
                        "bin_end": 42,
                        "count": 60,
                    },
                ],
            }
        ],
        "categorical_distributions": [
            {
                "column_name": "city",
                "total_values": 100,
                "categories": [
                    {"label": "Delhi", "count": 60},
                    {"label": "Mumbai", "count": 30},
                ],
                "other_count": 10,
            }
        ],
        "missing_values": [
            {
                "column_name": "age",
                "total_values": 100,
                "missing_values": 5,
                "available_values": 95,
                "missing_percentage": 5.0,
            }
        ],
        "correlation_heatmap": {
            "columns": ["age", "salary"],
            "matrix": [
                [1.0, 0.85],
                [0.85, 1.0],
            ],
        },
        "box_plots": [
            {
                "column_name": "age",
                "minimum": 18,
                "first_quartile": 25,
                "median": 30,
                "third_quartile": 40,
                "maximum": 60,
                "lower_whisker": 18,
                "upper_whisker": 60,
                "outliers": [],
            }
        ],
    }


def test_visualization_response_valid():
    data = get_valid_visualization_data()

    response = DatasetVisualizationResponse.model_validate(data)

    assert response.file_name == "customers.csv"
    assert response.total_rows == 100
    assert len(response.numerical_distributions) == 1
    assert len(response.categorical_distributions) == 1
    assert len(response.box_plots) == 1


def test_visualization_response_accepts_empty_lists():
    data = get_valid_visualization_data()

    data["numerical_distributions"] = []
    data["categorical_distributions"] = []
    data["missing_values"] = []
    data["box_plots"] = []

    response = DatasetVisualizationResponse.model_validate(data)

    assert response.numerical_distributions == []
    assert response.categorical_distributions == []
    assert response.missing_values == []
    assert response.box_plots == []


def test_visualization_response_accepts_empty_correlation_matrix():
    data = get_valid_visualization_data()

    data["correlation_heatmap"] = {
        "columns": [],
        "matrix": [],
    }

    response = DatasetVisualizationResponse.model_validate(data)

    assert response.correlation_heatmap.columns == []
    assert response.correlation_heatmap.matrix == []


def test_visualization_response_rejects_negative_bin_count():
    data = get_valid_visualization_data()
    data["numerical_distributions"][0]["bins"][0]["count"] = -1

    with pytest.raises(ValidationError):
        DatasetVisualizationResponse.model_validate(data)


def test_visualization_response_rejects_invalid_missing_percentage():
    data = get_valid_visualization_data()
    data["missing_values"][0]["missing_percentage"] = 120

    with pytest.raises(ValidationError):
        DatasetVisualizationResponse.model_validate(data)


def test_visualization_response_rejects_negative_total_rows():
    data = get_valid_visualization_data()
    data["total_rows"] = -1

    with pytest.raises(ValidationError):
        DatasetVisualizationResponse.model_validate(data)


def test_visualization_response_rejects_invalid_correlation_value():
    data = get_valid_visualization_data()
    data["correlation_heatmap"]["matrix"][0][1] = 2.0

    # The matrix currently accepts float values without a range
    # constraint. This test verifies that invalid values are rejected
    # once correlation validation is added to the schema.
    with pytest.raises(ValidationError):
        DatasetVisualizationResponse.model_validate(data)
