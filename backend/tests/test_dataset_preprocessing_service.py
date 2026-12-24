
import pandas as pd
import pytest

from app.schemas.dataset_preprocessing import (
    EncodingConfig,
    MissingValueConfig,
    PreprocessingRequest,
)
from app.services.dataset_preprocessing_service import (
    detect_column_types,
    generate_preprocessing_recommendations,
    preprocess_dataframe,
)


def test_detect_column_types():
    df = pd.DataFrame({
        "age": [20, 30, 40],
        "salary": [20000.0, 30000.0, 40000.0],
        "city": ["A", "B", "A"],
        "active": [True, False, True],
    })

    numerical, categorical = detect_column_types(df)

    assert numerical == ["age", "salary"]
    assert categorical == ["city", "active"]


def test_generate_recommendations():
    df = pd.DataFrame({
        "age": [20, None, 40, 50],
        "city": ["A", "B", None, "A"],
        "salary": [20000, 30000, 40000, 50000],
    })

    result = generate_preprocessing_recommendations(df)

    config = result["recommended_config"]

    assert config["mode"] == "automatic"
    assert config["missing_values"]["age"]["strategy"] == "median"
    assert (
        config["missing_values"]["city"]["strategy"]
        == "most_frequent"
    )
    assert config["encoding"]["city"]["strategy"] == "one_hot"
    assert config["scaling"]["salary"] == "standard"


def test_recommendations_exclude_target_column():
    df = pd.DataFrame({
        "age": [20, 30, 40],
        "target": [0, 1, 0],
    })

    result = generate_preprocessing_recommendations(
        df,
        target_column="target",
    )

    config = result["recommended_config"]

    assert "target" not in config["scaling"]
    assert "target" not in config["encoding"]
    assert result["warnings"]


def test_recommendations_reject_unknown_target():
    df = pd.DataFrame({"age": [20, 30]})

    with pytest.raises(ValueError, match="Target column not found"):
        generate_preprocessing_recommendations(
            df,
            target_column="unknown",
        )


def test_mean_imputation():
    df = pd.DataFrame({"age": [10.0, None, 30.0]})

    request = PreprocessingRequest(
        missing_values={
            "age": MissingValueConfig(strategy="mean")
        }
    )

    result, metadata = preprocess_dataframe(df, request)

    assert result["age"].tolist() == [10.0, 20.0, 30.0]
    assert metadata["processed_rows"] == 3


def test_median_imputation():
    df = pd.DataFrame({"age": [10.0, None, 30.0]})

    request = PreprocessingRequest(
        missing_values={
            "age": MissingValueConfig(strategy="median")
        }
    )

    result, _ = preprocess_dataframe(df, request)

    assert result["age"].tolist() == [10.0, 20.0, 30.0]


def test_most_frequent_imputation():
    df = pd.DataFrame({"city": ["A", None, "A", "B"]})

    request = PreprocessingRequest(
        missing_values={
            "city": MissingValueConfig(strategy="most_frequent")
        }
    )

    result, _ = preprocess_dataframe(df, request)

    assert result["city"].isna().sum() == 0
    assert result.loc[1, "city"] == "A"


def test_constant_imputation():
    df = pd.DataFrame({"city": ["A", None, "B"]})

    request = PreprocessingRequest(
        missing_values={
            "city": MissingValueConfig(
                strategy="constant",
                fill_value="Unknown",
            )
        }
    )

    result, _ = preprocess_dataframe(df, request)

    assert result.loc[1, "city"] == "Unknown"


def test_drop_rows_with_missing_values():
    df = pd.DataFrame({
        "age": [20, None, 40],
        "city": ["A", "B", "C"],
    })

    request = PreprocessingRequest(
        missing_values={
            "age": MissingValueConfig(strategy="drop_rows")
        }
    )

    result, metadata = preprocess_dataframe(df, request)

    assert len(result) == 2
    assert metadata["removed_rows"] == 1


def test_remove_duplicate_rows():
    df = pd.DataFrame({
        "age": [20, 20, 30],
        "city": ["A", "A", "B"],
    })

    request = PreprocessingRequest(remove_duplicates=True)

    result, metadata = preprocess_dataframe(df, request)

    assert len(result) == 2
    assert metadata["removed_rows"] == 1


def test_one_hot_encoding():
    df = pd.DataFrame({
        "city": ["A", "B", "A"],
        "age": [20, 30, 40],
    })

    request = PreprocessingRequest(
        encoding={
            "city": EncodingConfig(strategy="one_hot")
        }
    )

    result, _ = preprocess_dataframe(df, request)

    assert "city" not in result.columns
    assert "city_A" in result.columns
    assert "city_B" in result.columns
    assert result["city_A"].tolist() == [1, 0, 1]


def test_ordinal_encoding():
    df = pd.DataFrame({
        "level": ["Low", "Medium", "High"]
    })

    request = PreprocessingRequest(
        encoding={
            "level": EncodingConfig(
                strategy="ordinal",
                categories={
                    "Low": 0,
                    "Medium": 1,
                    "High": 2,
                },
            )
        }
    )

    result, _ = preprocess_dataframe(df, request)

    assert result["level"].tolist() == [0, 1, 2]


def test_standard_scaling():
    df = pd.DataFrame({"age": [10.0, 20.0, 30.0]})

    request = PreprocessingRequest(
        scaling={"age": "standard"}
    )

    result, _ = preprocess_dataframe(df, request)

    assert result["age"].mean() == pytest.approx(0.0)
    assert result["age"].std(ddof=0) == pytest.approx(1.0)


def test_minmax_scaling():
    df = pd.DataFrame({"age": [10.0, 20.0, 30.0]})

    request = PreprocessingRequest(
        scaling={"age": "minmax"}
    )

    result, _ = preprocess_dataframe(df, request)

    assert result["age"].min() == pytest.approx(0.0)
    assert result["age"].max() == pytest.approx(1.0)


def test_iqr_outlier_capping():
    df = pd.DataFrame({
        "salary": [10, 12, 13, 14, 15, 16, 1000]
    })

    request = PreprocessingRequest(
        outlier_handling={"salary": "iqr_cap"}
    )

    result, _ = preprocess_dataframe(df, request)

    assert result["salary"].max() < 1000
    assert len(result) == 7


def test_iqr_outlier_removal():
    df = pd.DataFrame({
        "salary": [10, 12, 13, 14, 15, 16, 1000]
    })

    request = PreprocessingRequest(
        outlier_handling={"salary": "iqr_remove"}
    )

    result, metadata = preprocess_dataframe(df, request)

    assert len(result) < 7
    assert metadata["removed_rows"] > 0


def test_drop_columns():
    df = pd.DataFrame({
        "age": [20, 30],
        "name": ["A", "B"],
    })

    request = PreprocessingRequest(
        drop_columns=["name"]
    )

    result, metadata = preprocess_dataframe(df, request)

    assert list(result.columns) == ["age"]
    assert metadata["processed_columns"] == 1


def test_target_column_cannot_be_modified():
    df = pd.DataFrame({
        "age": [20, 30],
        "target": [0, 1],
    })

    request = PreprocessingRequest.model_construct(
        target_column="target",
        scaling={"target": "standard"},
    )

    with pytest.raises(ValueError, match="Target column"):
        preprocess_dataframe(df, request)

def test_unknown_column_is_rejected():
    df = pd.DataFrame({"age": [20, 30]})

    request = PreprocessingRequest(
        scaling={"salary": "standard"}
    )

    with pytest.raises(ValueError, match="Unknown columns"):
        preprocess_dataframe(df, request)


def test_drop_and_transform_same_column_is_rejected():
    df = pd.DataFrame({"age": [20, 30]})

    request = PreprocessingRequest(
        drop_columns=["age"],
        scaling={"age": "standard"},
    )

    with pytest.raises(ValueError, match="dropped and transformed"):
        preprocess_dataframe(df, request)


def test_original_dataframe_is_not_modified():
    df = pd.DataFrame({
        "age": [10.0, None, 30.0]
    })

    original = df.copy(deep=True)

    request = PreprocessingRequest(
        missing_values={
            "age": MissingValueConfig(strategy="mean")
        }
    )

    preprocess_dataframe(df, request)

    pd.testing.assert_frame_equal(df, original)


def test_empty_dataset_is_rejected():
    df = pd.DataFrame({"age": []})

    request = PreprocessingRequest()

    with pytest.raises(ValueError, match="no rows"):
        preprocess_dataframe(df, request)
