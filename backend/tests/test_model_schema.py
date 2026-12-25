
import pytest
from pydantic import ValidationError

from app.schemas.model import ModelCreate, ModelUpdate


def test_file_model_creation():
    model = ModelCreate(
        name="Customer Churn",
        integration_type="file",
        ml_task="classification",
    )

    assert model.name == "Customer Churn"
    assert model.integration_type == "file"
    assert model.ml_task == "classification"


def test_api_model_creation():
    model = ModelCreate(
        name="Customer Churn API",
        integration_type="api",
        ml_task="classification",
        api_endpoint="https://example.com/predict",
        http_method="POST",
    )

    assert model.api_endpoint == "https://example.com/predict"
    assert model.http_method == "POST"


def test_api_model_requires_endpoint():
    with pytest.raises(ValidationError):
        ModelCreate(
            name="API Model",
            integration_type="api",
            ml_task="classification",
            http_method="POST",
        )


def test_api_model_requires_http_method():
    with pytest.raises(ValidationError):
        ModelCreate(
            name="API Model",
            integration_type="api",
            ml_task="classification",
            api_endpoint="https://example.com/predict",
        )


def test_file_model_rejects_api_settings():
    with pytest.raises(ValidationError):
        ModelCreate(
            name="File Model",
            integration_type="file",
            ml_task="regression",
            api_endpoint="https://example.com/predict",
            http_method="POST",
        )


def test_invalid_integration_type():
    with pytest.raises(ValidationError):
        ModelCreate(
            name="Invalid Model",
            integration_type="database",
            ml_task="classification",
        )


def test_invalid_ml_task():
    with pytest.raises(ValidationError):
        ModelCreate(
            name="Invalid Model",
            integration_type="file",
            ml_task="clustering",
        )


def test_model_update():
    update = ModelUpdate(
        name="Updated Model",
        description="Updated description",
    )

    assert update.name == "Updated Model"
    assert update.description == "Updated description"


def test_model_update_allows_empty_payload():
    update = ModelUpdate()

    assert update.model_dump(exclude_unset=True) == {}


def test_model_update_rejects_empty_name():
    with pytest.raises(ValidationError):
        ModelUpdate(name="")
