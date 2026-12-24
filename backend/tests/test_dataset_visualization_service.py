
import numpy as np
import pandas as pd
import pytest

from app.services import dataset_visualization_service as visualization_service


def test_numerical_distribution():
    series = pd.Series(
        [10, 20, 30, 40, 50],
        name="age",
    )

    result = visualization_service._generate_numerical_distribution(
        series
    )

    assert result["column_name"] == "age"
    assert result["total_values"] == 5
    assert len(result["bins"]) == 10
    assert sum(item["count"] for item in result["bins"]) == 5


def test_numerical_distribution_with_missing_values():
    series = pd.Series(
        [10, 20, np.nan, 40],
        name="age",
    )

    result = visualization_service._generate_numerical_distribution(
        series
    )

    assert result["total_values"] == 3
    assert sum(item["count"] for item in result["bins"]) == 3


def test_numerical_distribution_empty_column():
    series = pd.Series(
        [np.nan, np.nan],
        name="age",
    )

    result = visualization_service._generate_numerical_distribution(
        series
    )

    assert result["total_values"] == 0
    assert result["bins"] == []


def test_categorical_distribution():
    series = pd.Series(
        ["Delhi", "Mumbai", "Delhi", "Chennai", "Mumbai"],
        name="city",
    )

    result = visualization_service._generate_categorical_distribution(
        series
    )

    assert result["column_name"] == "city"
    assert result["total_values"] == 5
    assert result["categories"][0] == {
        "label": "Delhi",
        "count": 2,
    }
    assert result["other_count"] == 0


def test_categorical_distribution_top_ten():
    series = pd.Series(
        [f"Category_{i}" for i in range(15)],
        name="category",
    )

    result = visualization_service._generate_categorical_distribution(
        series
    )

    assert len(result["categories"]) == 10
    assert result["other_count"] == 5


def test_categorical_distribution_with_missing_values():
    series = pd.Series(
        ["Delhi", None, "Mumbai", None],
        name="city",
    )

    result = visualization_service._generate_categorical_distribution(
        series
    )

    assert result["total_values"] == 2
    assert sum(
        item["count"] for item in result["categories"]
    ) == 2


def test_missing_value_visualization():
    series = pd.Series(
        [10, 20, np.nan, 40],
        name="age",
    )

    result = visualization_service._generate_missing_value_visualization(
        series
    )

    assert result["total_values"] == 4
    assert result["missing_values"] == 1
    assert result["available_values"] == 3
    assert result["missing_percentage"] == 25.0


def test_missing_value_visualization_empty_column():
    series = pd.Series([], dtype=float, name="age")

    result = visualization_service._generate_missing_value_visualization(
        series
    )

    assert result["total_values"] == 0
    assert result["missing_values"] == 0
    assert result["available_values"] == 0
    assert result["missing_percentage"] == 0.0


def test_correlation_heatmap():
    df = pd.DataFrame({
        "age": [10, 20, 30, 40],
        "salary": [100, 200, 300, 400],
        "city": ["A", "B", "C", "D"],
    })

    result = visualization_service._generate_correlation_heatmap(df)

    assert result["columns"] == ["age", "salary"]
    assert len(result["matrix"]) == 2
    assert result["matrix"][0][0] == 1.0
    assert result["matrix"][0][1] == 1.0


def test_correlation_heatmap_no_numerical_columns():
    df = pd.DataFrame({
        "city": ["Delhi", "Mumbai"],
        "country": ["India", "India"],
    })

    result = visualization_service._generate_correlation_heatmap(df)

    assert result == {
        "columns": [],
        "matrix": [],
    }


def test_correlation_heatmap_constant_column():
    df = pd.DataFrame({
        "age": [10, 20, 30],
        "constant": [5, 5, 5],
    })

    result = visualization_service._generate_correlation_heatmap(df)

    assert result["columns"] == ["age", "constant"]
    assert result["matrix"][0][0] == 1.0
    assert result["matrix"][0][1] is None
    assert result["matrix"][1][0] is None


def test_box_plot_statistics():
    series = pd.Series(
        [1, 2, 3, 4, 5],
        name="age",
    )

    result = visualization_service._generate_box_plot(series)

    assert result["column_name"] == "age"
    assert result["minimum"] == 1.0
    assert result["first_quartile"] == 2.0
    assert result["median"] == 3.0
    assert result["third_quartile"] == 4.0
    assert result["maximum"] == 5.0
    assert result["outliers"] == []


def test_box_plot_detects_outliers():
    series = pd.Series(
        [10, 11, 12, 13, 14, 100],
        name="salary",
    )

    result = visualization_service._generate_box_plot(series)

    assert result["outliers"] == [100.0]
    assert result["upper_whisker"] == 14.0


def test_box_plot_empty_column():
    series = pd.Series(
        [np.nan, np.nan],
        name="age",
    )

    result = visualization_service._generate_box_plot(series)

    assert result is None


def test_generate_dataset_visualizations():
    df = pd.DataFrame({
        "age": [20, 30, 40, 50],
        "salary": [20000, 30000, 40000, 50000],
        "city": ["Delhi", "Mumbai", "Delhi", "Chennai"],
        "active": [True, False, True, False],
    })

    result = visualization_service.generate_dataset_visualizations(df)

    assert result["total_rows"] == 4
    assert result["total_columns"] == 4
    assert len(result["numerical_distributions"]) == 2
    assert len(result["categorical_distributions"]) == 2
    assert len(result["missing_values"]) == 4
    assert len(result["box_plots"]) == 2
    assert len(result["correlation_heatmap"]["columns"]) == 2


def test_generate_dataset_visualizations_empty_dataframe():
    df = pd.DataFrame()

    result = visualization_service.generate_dataset_visualizations(df)

    assert result["total_rows"] == 0
    assert result["total_columns"] == 0
    assert result["numerical_distributions"] == []
    assert result["categorical_distributions"] == []
    assert result["missing_values"] == []
    assert result["box_plots"] == []
    assert result["correlation_heatmap"] == {
        "columns": [],
        "matrix": [],
    }


def test_get_dataset_visualizations_file_not_found():
    with pytest.raises(FileNotFoundError):
        visualization_service.get_dataset_visualizations(
            "missing.csv",
            "csv",
        )


def test_get_dataset_visualizations_invalid_file_type():
    with pytest.raises(
        ValueError,
        match="Unable to generate visualizations for JSON file",
    ):
        visualization_service.get_dataset_visualizations(
            "dataset.json",
            "json",
        )


def test_get_dataset_visualizations_csv(tmp_path):
    file_path = tmp_path / "dataset.csv"

    pd.DataFrame({
        "age": [20, 30, 40],
        "city": ["Delhi", "Mumbai", "Delhi"],
    }).to_csv(file_path, index=False)

    result = visualization_service.get_dataset_visualizations(
        str(file_path),
        "csv",
    )

    assert result["total_rows"] == 3
    assert result["total_columns"] == 2
    assert len(result["numerical_distributions"]) == 1


def test_get_dataset_visualizations_xlsx(tmp_path):
    file_path = tmp_path / "dataset.xlsx"

    pd.DataFrame({
        "age": [20, 30, 40],
        "city": ["Delhi", "Mumbai", "Delhi"],
    }).to_excel(file_path, index=False)

    result = visualization_service.get_dataset_visualizations(
        str(file_path),
        "xlsx",
    )

    assert result["total_rows"] == 3
    assert result["total_columns"] == 2
    assert len(result["numerical_distributions"]) == 1
