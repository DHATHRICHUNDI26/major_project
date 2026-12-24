
import pandas as pd
import pytest

from app.services.dataset_insights_service import (
    generate_dataset_insights,
    get_dataset_insights,
)

def test_insights_summary_and_column_classification():
    df = pd.DataFrame({
        "age": [20, 25, 30, 35],
        "city": ["A", "B", "A", "C"],
        "active": [True, False, True, False],
        "joined": pd.to_datetime([
            "2024-01-01",
            "2024-01-02",
            "2024-01-03",
            "2024-01-04",
        ]),
    })

    result = generate_dataset_insights(df)

    summary = result["dataset_summary"]

    assert summary["total_rows"] == 4
    assert summary["total_columns"] == 4
    assert summary["numerical_columns"] == 1
    assert summary["categorical_columns"] == 1
    assert summary["boolean_columns"] == 1
    assert summary["datetime_columns"] == 1

def test_insights_missing_values_and_quality_score():
    df = pd.DataFrame({
        "age": [20, None, 30, 40],
        "city": ["A", "B", None, "A"],
    })

    result = generate_dataset_insights(df)

    assert result["quality_score"]["factors"]["missing_values"] == 75.0

def test_insights_detects_duplicate_rows():
    df = pd.DataFrame({
        "age": [20, 20, 30],
        "city": ["A", "A", "B"],
    })

    result = generate_dataset_insights(df)

    assert result["ml_suitability"]["assessment"] == (
        "requires_preprocessing"
    )

def test_insights_detects_constant_columns():
    df = pd.DataFrame({
        "age": [20, 25, 30],
        "country": ["India", "India", "India"],
    })

    result = generate_dataset_insights(df)

    assert len(result["column_insights"]["constant_columns"]) == 1
    assert (
        result["column_insights"]["constant_columns"][0]["name"]
        == "country"
    )

def test_insights_detects_all_null_columns_separately():
    df = pd.DataFrame({
        "age": [20, 25, 30],
        "empty": [None, None, None],
    })

    result = generate_dataset_insights(df)

    assert len(result["column_insights"]["all_null_columns"]) == 1
    assert result["column_insights"]["constant_columns"] == []

def test_insights_detects_high_cardinality_categorical_column():
    df = pd.DataFrame({
        "category": [f"category_{i}" for i in range(100)],
    })

    result = generate_dataset_insights(df)

    assert len(result["column_insights"]["high_cardinality"]) == 1

def test_insights_detects_potential_numeric_identifier():
    df = pd.DataFrame({
        "customer_id": list(range(1, 101)),
        "age": [25] * 100,
    })

    result = generate_dataset_insights(df)

    customer_id = result["column_insights"]["numerical"][0]

    assert customer_id["name"] == "customer_id"
    assert customer_id["is_potential_identifier"] is True

def test_insights_detects_positive_and_negative_correlations():
    df = pd.DataFrame({
        "age": list(range(1, 101)),
        "income": [i * 100 for i in range(1, 101)],
        "inverse": [101 - i for i in range(1, 101)],
    })

    result = generate_dataset_insights(df)

    pairs = result["correlation_insights"]["highly_correlated_pairs"]

    assert len(pairs) == 3
    assert any(pair["correlation"] > 0 for pair in pairs)
    assert any(pair["correlation"] < 0 for pair in pairs)

def test_insights_skips_constant_column_correlations():
    df = pd.DataFrame({
        "age": [20, 25, 30, 35],
        "constant": [1, 1, 1, 1],
    })

    result = generate_dataset_insights(df)

    assert result["correlation_insights"]["highly_correlated_pairs"] == []

def test_insights_infers_datetime_strings():
    df = pd.DataFrame({
        "joined": [
            "2024-01-01",
            "2024-01-02",
            "2024-01-03",
            "2024-01-04",
        ],
    })

    result = generate_dataset_insights(df)

    assert result["dataset_summary"]["datetime_columns"] == 1

def test_insights_does_not_infer_numeric_strings_as_datetime():
    df = pd.DataFrame({
        "code": ["10001", "10002", "10003", "10004"],
    })

    result = generate_dataset_insights(df)

    assert result["dataset_summary"]["datetime_columns"] == 0
    assert result["dataset_summary"]["categorical_columns"] == 1

def test_insights_returns_perfect_score_for_empty_dataframe():
    df = pd.DataFrame()

    result = generate_dataset_insights(df)

    assert result["quality_score"]["score"] == 100.0
    assert result["quality_score"]["grade"] == "Excellent"

def test_get_dataset_insights_csv(tmp_path):
    file_path = tmp_path / "customers.csv"

    pd.DataFrame({
        "age": [20, 25, 30],
        "city": ["A", "B", "C"],
    }).to_csv(file_path, index=False)

    result = get_dataset_insights(str(file_path), "csv")

    assert result["dataset_summary"]["total_rows"] == 3
    assert result["dataset_summary"]["total_columns"] == 2

def test_get_dataset_insights_xlsx(tmp_path):
    file_path = tmp_path / "customers.xlsx"

    pd.DataFrame({
        "age": [20, 25, 30],
        "city": ["A", "B", "C"],
    }).to_excel(file_path, index=False)

    result = get_dataset_insights(str(file_path), "xlsx")

    assert result["dataset_summary"]["total_rows"] == 3

def test_get_dataset_insights_missing_file():
    with pytest.raises(FileNotFoundError):
        get_dataset_insights(
            "missing_dataset.csv",
            "csv",
        )

def test_get_dataset_insights_unsupported_file_type():
    with pytest.raises(ValueError, match="Unable to generate insights"):
        get_dataset_insights(
            "dataset.json",
            "json",
        )