
import uuid

import pytest
from pydantic import ValidationError

from app.schemas.dataset_preprocessing import (
    MissingValueConfig,
    EncodingConfig,
    PreprocessingRequest,
    PreprocessingRecommendationResponse,
    DatasetVersionResponse,
)


def test_valid_missing_value_config():
    config = MissingValueConfig(strategy="mean")
    assert config.strategy == "mean"


def test_constant_imputation_requires_fill_value():
    with pytest.raises(ValidationError):
        MissingValueConfig(strategy="constant")


def test_constant_imputation_accepts_fill_value():
    config = MissingValueConfig(
        strategy="constant",
        fill_value=0,
    )

    assert config.fill_value == 0


def test_fill_value_not_allowed_for_mean():
    with pytest.raises(ValidationError):
        MissingValueConfig(
            strategy="mean",
            fill_value=10,
        )


def test_valid_one_hot_encoding():
    config = EncodingConfig(strategy="one_hot")
    assert config.strategy == "one_hot"


def test_ordinal_encoding_requires_categories():
    with pytest.raises(ValidationError):
        EncodingConfig(strategy="ordinal")


def test_valid_ordinal_encoding():
    config = EncodingConfig(
        strategy="ordinal",
        categories={
            "low": 0,
            "medium": 1,
            "high": 2,
        },
    )

    assert config.categories["high"] == 2


def test_default_preprocessing_request():
    request = PreprocessingRequest()

    assert request.mode == "manual"
    assert request.remove_duplicates is False
    assert request.missing_values == {}
    assert request.encoding == {}
    assert request.scaling == {}
    assert request.outlier_handling == {}
    assert request.drop_columns == []


def test_valid_manual_preprocessing_request():
    request = PreprocessingRequest(
        mode="manual",
        target_column="target",
        missing_values={
            "age": MissingValueConfig(strategy="median"),
        },
        remove_duplicates=True,
        encoding={
            "city": EncodingConfig(strategy="one_hot"),
        },
        scaling={
            "salary": "standard",
        },
        outlier_handling={
            "salary": "iqr_cap",
        },
        drop_columns=["unused_column"],
    )

    assert request.mode == "manual"
    assert request.target_column == "target"
    assert request.remove_duplicates is True


def test_target_column_cannot_be_modified():
    with pytest.raises(ValidationError):
        PreprocessingRequest(
            target_column="target",
            scaling={"target": "standard"},
        )


def test_target_column_cannot_be_dropped():
    with pytest.raises(ValidationError):
        PreprocessingRequest(
            target_column="target",
            drop_columns=["target"],
        )


def test_duplicate_drop_columns_are_rejected():
    with pytest.raises(ValidationError):
        PreprocessingRequest(
            drop_columns=["age", "age"],
        )


def test_empty_drop_column_name_is_rejected():
    with pytest.raises(ValidationError):
        PreprocessingRequest(
            drop_columns=["age", "  "],
        )


def test_valid_automatic_mode():
    request = PreprocessingRequest(
        mode="automatic",
        target_column="target",
    )

    assert request.mode == "automatic"


def test_valid_recommendation_response():
    dataset_id = uuid.uuid4()

    response = PreprocessingRecommendationResponse(
        dataset_id=dataset_id,
        numerical_columns=["age", "salary"],
        categorical_columns=["city"],
        recommended_config=PreprocessingRequest(
            mode="automatic",
        ),
        warnings=[],
    )

    assert response.dataset_id == dataset_id
    assert len(response.numerical_columns) == 2


def test_valid_dataset_version_response():
    response = DatasetVersionResponse(
        id=uuid.uuid4(),
        dataset_id=uuid.uuid4(),
        version_number=1,
        file_size=1024,
        row_count=100,
        column_count=5,
    )

    assert response.version_number == 1
    assert response.file_size == 1024


def test_dataset_version_rejects_zero_version():
    with pytest.raises(ValidationError):
        DatasetVersionResponse(
            id=uuid.uuid4(),
            dataset_id=uuid.uuid4(),
            version_number=0,
            file_size=1024,
            column_count=5,
        )


def test_dataset_version_rejects_zero_file_size():
    with pytest.raises(ValidationError):
        DatasetVersionResponse(
            id=uuid.uuid4(),
            dataset_id=uuid.uuid4(),
            version_number=1,
            file_size=0,
            column_count=5,
        )
