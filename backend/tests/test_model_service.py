
import uuid

from unittest.mock import MagicMock

import pytest

from app.models.model import MLModel
from app.models.model_version import ModelVersion
from app.schemas.model import ModelCreate
from app.services.model_service import (
    register_model,
    get_user_models,
    get_user_model,
)


@pytest.fixture
def mock_db():
    db = MagicMock()
    added_objects = []

    def add_object(obj):
        # Simulate database-generated UUIDs during flush.
        if getattr(obj, "id", None) is None:
            obj.id = uuid.uuid4()

        added_objects.append(obj)

    db.add.side_effect = add_object
    db.added_objects = added_objects

    return db


@pytest.fixture
def user_id():
    return uuid.uuid4()


def test_register_file_based_model(
    mock_db,
    user_id,
):
    model_data = ModelCreate(
        name="Random Forest Model",
        description="Classification model",
        integration_type="file",
        ml_task="classification",
        algorithm="RandomForestClassifier",
    )

    file_path = "uploads/models/test/model.pkl"

    result = register_model(
        db=mock_db,
        user_id=user_id,
        model_data=model_data,
        model_file_path=file_path,
    )

    assert result.user_id == user_id
    assert result.name == "Random Forest Model"
    assert result.integration_type == "file"
    assert result.registration_status == "Active"
    assert result.health_status == "Not Evaluated"

    mock_db.commit.assert_called_once()
    mock_db.refresh.assert_called_once_with(result)


def test_file_registration_creates_initial_active_version(
    mock_db,
    user_id,
):
    model_data = ModelCreate(
        name="Regression Model",
        integration_type="file",
        ml_task="regression",
        algorithm="LinearRegression",
        preprocessing_config={"scaling": "standard"},
    )

    file_path = "uploads/models/test/model.joblib"

    result = register_model(
        db=mock_db,
        user_id=user_id,
        model_data=model_data,
        model_file_path=file_path,
    )

    versions = [
        obj
        for obj in mock_db.added_objects
        if isinstance(obj, ModelVersion)
    ]

    assert len(versions) == 1

    version = versions[0]

    assert version.model_id == result.id
    assert version.version_number == 1
    assert version.version_status == "Active"
    assert version.model_file_path == file_path
    assert version.algorithm == "LinearRegression"
    assert version.preprocessing_config == {
        "scaling": "standard"
    }
    assert version.promoted_at is not None

    assert result.current_version_id == version.id


def test_register_api_based_model_without_version(
    mock_db,
    user_id,
):
    model_data = ModelCreate(
        name="External API Model",
        integration_type="api",
        ml_task="classification",
        algorithm="XGBoost",
        api_endpoint="https://example.com/predict",
        http_method="POST",
    )

    result = register_model(
        db=mock_db,
        user_id=user_id,
        model_data=model_data,
    )

    versions = [
        obj
        for obj in mock_db.added_objects
        if isinstance(obj, ModelVersion)
    ]

    assert result.integration_type == "api"
    assert result.api_endpoint == "https://example.com/predict"
    assert result.http_method == "POST"

    assert versions == []
    assert result.current_version_id is None

    assert result.registration_status == "Active"
    assert result.health_status == "Not Evaluated"

    mock_db.commit.assert_called_once()


def test_file_registration_requires_model_file(
    mock_db,
    user_id,
):
    model_data = ModelCreate(
        name="Missing File Model",
        integration_type="file",
        ml_task="classification",
    )

    with pytest.raises(
        ValueError,
        match="Model file is required",
    ):
        register_model(
            db=mock_db,
            user_id=user_id,
            model_data=model_data,
        )

    mock_db.add.assert_not_called()
    mock_db.commit.assert_not_called()


def test_api_registration_rejects_model_file(
    mock_db,
    user_id,
):
    model_data = ModelCreate(
        name="API Model",
        integration_type="api",
        ml_task="regression",
        api_endpoint="https://example.com/predict",
        http_method="POST",
    )

    with pytest.raises(
        ValueError,
        match="API-based models cannot have",
    ):
        register_model(
            db=mock_db,
            user_id=user_id,
            model_data=model_data,
            model_file_path="uploads/models/test/model.pkl",
        )

    mock_db.add.assert_not_called()
    mock_db.commit.assert_not_called()


def test_registration_rolls_back_on_database_failure(
    mock_db,
    user_id,
):
    model_data = ModelCreate(
        name="Failed Registration Model",
        integration_type="file",
        ml_task="classification",
    )

    mock_db.commit.side_effect = RuntimeError(
        "Database commit failed"
    )

    with pytest.raises(
        RuntimeError,
        match="Database commit failed",
    ):
        register_model(
            db=mock_db,
            user_id=user_id,
            model_data=model_data,
            model_file_path="uploads/models/test/model.pkl",
        )

    mock_db.rollback.assert_called_once()

def test_get_user_models_returns_only_user_models(
    mock_db,
    user_id,
):
    models = [
        MLModel(id=uuid.uuid4(), user_id=user_id, name="Model A"),
        MLModel(id=uuid.uuid4(), user_id=user_id, name="Model B"),
    ]

    mock_query = mock_db.query.return_value
    mock_filter = mock_query.filter.return_value
    mock_order = mock_filter.order_by.return_value
    mock_order.all.return_value = models

    result = get_user_models(
        db=mock_db,
        user_id=user_id,
    )

    assert result == models

    mock_db.query.assert_called_once_with(MLModel)
    mock_query.filter.assert_called_once()
    mock_filter.order_by.assert_called_once()

    order_expression = mock_filter.order_by.call_args.args[0]

    assert order_expression.compare(
    MLModel.created_at.desc()
)
    mock_order.all.assert_called_once()


def test_get_user_models_returns_empty_list(
    mock_db,
    user_id,
):
    mock_order = (
        mock_db.query.return_value
        .filter.return_value
        .order_by.return_value
    )
    mock_order.all.return_value = []

    result = get_user_models(
        db=mock_db,
        user_id=user_id,
    )

    assert result == []


def test_get_user_model_filters_by_model_and_user(
    mock_db,
    user_id,
):
    model_id = uuid.uuid4()

    model = MLModel(
        id=model_id,
        user_id=user_id,
        name="My Model",
    )

    mock_filter = (
        mock_db.query.return_value.filter
    )
    mock_filter.return_value.first.return_value = model

    result = get_user_model(
        db=mock_db,
        model_id=model_id,
        user_id=user_id,
    )

    assert result == model

    mock_db.query.assert_called_once_with(MLModel)

    filter_args = mock_filter.call_args.args

    assert len(filter_args) == 2

    assert filter_args[0].left.compare(
    MLModel.__table__.c.id
    )
    assert filter_args[0].right.value == model_id

    assert filter_args[1].left.compare(
    MLModel.__table__.c.user_id
    )
    assert filter_args[1].right.value == user_id


def test_get_user_model_returns_none_when_not_found(
    mock_db,
    user_id,
):
    mock_filter = (
        mock_db.query.return_value.filter
    )
    mock_filter.return_value.first.return_value = None

    result = get_user_model(
        db=mock_db,
        model_id=uuid.uuid4(),
        user_id=user_id,
    )

    assert result is None
