
import json
import uuid

from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from app.api import models as models_api
from app.api.deps import get_current_user
from app.database.session import get_db
from app.main import app


@pytest.fixture
def test_client():
    user_id = uuid.uuid4()

    current_user = SimpleNamespace(
        id=user_id,
        is_active=True,
    )

    db = MagicMock()

    def override_get_current_user():
        return current_user

    def override_get_db():
        yield db

    app.dependency_overrides[get_current_user] = (
        override_get_current_user
    )
    app.dependency_overrides[get_db] = override_get_db

    client = TestClient(app)

    yield client, user_id, db

    app.dependency_overrides.clear()


def create_model(user_id, **overrides):
    model_data = {
        "id": uuid.uuid4(),
        "user_id": user_id,
        "name": "Test Model",
        "description": "Test model description",
        "integration_type": "file",
        "ml_task": "classification",
        "algorithm": "Random Forest",
        "api_endpoint": None,
        "http_method": None,
        "input_schema": {"features": ["age", "income"]},
        "output_schema": {"prediction": "integer"},
        "preprocessing_config": None,
        "current_version_id": uuid.uuid4(),
        "registration_status": "Active",
        "health_status": "Not Evaluated",
        "created_at": datetime.now(timezone.utc),
        "updated_at": datetime.now(timezone.utc),
    }

    model_data.update(overrides)

    return SimpleNamespace(**model_data)

def test_register_file_model_success(
    test_client,
    monkeypatch,
):
    client, user_id, db = test_client

    model = create_model(user_id)

    async def mock_save_uploaded_model(file, user_id):
        return "uploads/models/test/model.pkl", 2048

    def mock_register_model(
        db,
        user_id,
        model_data,
        model_file_path=None,
    ):
        assert model_data.name == "Test Model"
        assert model_data.integration_type == "file"
        assert model_file_path == "uploads/models/test/model.pkl"
        return model

    monkeypatch.setattr(
        models_api.model_file_service,
        "save_uploaded_model",
        mock_save_uploaded_model,
    )

    monkeypatch.setattr(
        models_api,
        "register_model",
        mock_register_model,
    )

    response = client.post(
        "/models/file",
        data={
            "model_data": json.dumps({
                "name": "Test Model",
                "description": "Test model description",
                "integration_type": "file",
                "ml_task": "classification",
                "algorithm": "Random Forest",
            })
        },
        files={
            "file": (
                "model.pkl",
                b"fake model content",
                "application/octet-stream",
            )
        },
    )

    assert response.status_code == 201

    data = response.json()

    assert data["id"] == str(model.id)
    assert data["user_id"] == str(user_id)
    assert data["name"] == "Test Model"
    assert data["integration_type"] == "file"
    assert data["registration_status"] == "Active"


def test_register_file_model_invalid_metadata(
    test_client,
    monkeypatch,
):
    client, user_id, db = test_client

    save_called = False

    async def mock_save_uploaded_model(file, user_id):
        nonlocal save_called
        save_called = True
        return "uploads/models/test/model.pkl", 2048

    monkeypatch.setattr(
        models_api.model_file_service,
        "save_uploaded_model",
        mock_save_uploaded_model,
    )

    response = client.post(
        "/models/file",
        data={
            "model_data": "{invalid json"
        },
        files={
            "file": (
                "model.pkl",
                b"fake model content",
                "application/octet-stream",
            )
        },
    )

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "Invalid model registration data"
    )

    assert save_called is False

def test_register_file_model_wrong_integration_type(
    test_client,
    monkeypatch,
):
    client, user_id, db = test_client

    save_called = False

    async def mock_save_uploaded_model(file, user_id):
        nonlocal save_called
        save_called = True
        return "uploads/models/test/model.pkl", 2048

    monkeypatch.setattr(
        models_api.model_file_service,
        "save_uploaded_model",
        mock_save_uploaded_model,
    )

    response = client.post(
        "/models/file",
        data={
            "model_data": json.dumps({
                "name": "API Model",
                "integration_type": "api",
                "ml_task": "classification",
                "api_endpoint": "https://example.com/predict",
                "http_method": "POST",
            })
        },
        files={
            "file": (
                "model.pkl",
                b"fake model content",
                "application/octet-stream",
            )
        },
    )

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "File registration requires integration_type='file'"
    )
    assert save_called is False


def test_register_file_model_upload_validation_error(
    test_client,
    monkeypatch,
):
    client, user_id, db = test_client

    async def mock_save_uploaded_model(file, user_id):
        raise ValueError("Only PKL and Joblib model files are supported")

    monkeypatch.setattr(
        models_api.model_file_service,
        "save_uploaded_model",
        mock_save_uploaded_model,
    )

    response = client.post(
        "/models/file",
        data={
            "model_data": json.dumps({
                "name": "Test Model",
                "integration_type": "file",
                "ml_task": "classification",
            })
        },
        files={
            "file": (
                "model.txt",
                b"invalid model content",
                "text/plain",
            )
        },
    )

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "Only PKL and Joblib model files are supported"
    )


def test_register_file_model_database_failure(
    test_client,
    monkeypatch,
):
    client, user_id, db = test_client

    saved_file_path = "uploads/models/test/model.pkl"
    deleted_files = []

    async def mock_save_uploaded_model(file, user_id):
        return saved_file_path, 2048

    def mock_register_model(
        db,
        user_id,
        model_data,
        model_file_path=None,
    ):
        raise RuntimeError("Database registration failed")

    def mock_delete_uploaded_model(file_path, user_id):
        deleted_files.append((file_path, user_id))

    monkeypatch.setattr(
        models_api.model_file_service,
        "save_uploaded_model",
        mock_save_uploaded_model,
    )

    monkeypatch.setattr(
        models_api,
        "register_model",
        mock_register_model,
    )

    monkeypatch.setattr(
        models_api.model_file_service,
        "delete_uploaded_model",
        mock_delete_uploaded_model,
    )

    response = client.post(
        "/models/file",
        data={
            "model_data": json.dumps({
                "name": "Test Model",
                "integration_type": "file",
                "ml_task": "classification",
            })
        },
        files={
            "file": (
                "model.pkl",
                b"fake model content",
                "application/octet-stream",
            )
        },
    )

    assert response.status_code == 500
    assert response.json()["detail"] == "Model registration failed"

    assert deleted_files == [
        (saved_file_path, user_id)
    ]

def test_register_api_model_success(
    test_client,
    monkeypatch,
):
    client, user_id, db = test_client

    model = create_model(
        user_id,
        integration_type="api",
        api_endpoint="https://example.com/predict",
        http_method="POST",
        current_version_id=None,
    )

    def mock_register_model(
        db,
        user_id,
        model_data,
        model_file_path=None,
    ):
        assert model_data.integration_type == "api"
        assert model_data.api_endpoint == (
            "https://example.com/predict"
        )
        assert model_file_path is None

        return model

    monkeypatch.setattr(
        models_api,
        "register_model",
        mock_register_model,
    )

    response = client.post(
        "/models/api",
        json={
            "name": "External API Model",
            "description": "Externally hosted model",
            "integration_type": "api",
            "ml_task": "classification",
            "algorithm": "Random Forest",
            "api_endpoint": "https://example.com/predict",
            "http_method": "POST",
        },
    )

    assert response.status_code == 201

    data = response.json()

    assert data["id"] == str(model.id)
    assert data["user_id"] == str(user_id)
    assert data["integration_type"] == "api"
    assert data["api_endpoint"] == (
        "https://example.com/predict"
    )
    assert data["http_method"] == "POST"
    assert data["current_version_id"] is None


def test_register_api_model_wrong_integration_type(
    test_client,
    monkeypatch,
):
    client, user_id, db = test_client

    register_called = False

    def mock_register_model(**kwargs):
        nonlocal register_called
        register_called = True

    monkeypatch.setattr(
        models_api,
        "register_model",
        mock_register_model,
    )

    response = client.post(
        "/models/api",
        json={
            "name": "File Model",
            "integration_type": "file",
            "ml_task": "classification",
        },
    )

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "API registration requires integration_type='api'"
    )

    assert register_called is False


def test_register_api_model_database_failure(
    test_client,
    monkeypatch,
):
    client, user_id, db = test_client

    def mock_register_model(**kwargs):
        raise RuntimeError("Database registration failed")

    monkeypatch.setattr(
        models_api,
        "register_model",
        mock_register_model,
    )

    response = client.post(
        "/models/api",
        json={
            "name": "External API Model",
            "integration_type": "api",
            "ml_task": "classification",
            "api_endpoint": "https://example.com/predict",
            "http_method": "POST",
        },
    )

    assert response.status_code == 500
    assert response.json()["detail"] == (
        "Model registration failed"
    )


def test_list_models_success(
    test_client,
    monkeypatch,
):
    client, user_id, db = test_client

    model_one = create_model(user_id, name="Model One")
    model_two = create_model(user_id, name="Model Two")

    authenticated_user_id = user_id

    def mock_get_user_models(db, user_id):
        assert user_id == authenticated_user_id
        return [model_one, model_two]

    monkeypatch.setattr(
        models_api,
        "get_user_models",
        mock_get_user_models,
    )

    response = client.get("/models")

    assert response.status_code == 200

    data = response.json()

    assert len(data) == 2
    assert data[0]["name"] == "Model One"
    assert data[1]["name"] == "Model Two"

    assert all(
        item["user_id"] == str(authenticated_user_id)
        for item in data
    )


def test_list_models_empty(
    test_client,
    monkeypatch,
):
    client, user_id, db = test_client

    authenticated_user_id = user_id

    def mock_get_user_models(db, user_id):
        assert user_id == authenticated_user_id
        return []

    monkeypatch.setattr(
        models_api,
        "get_user_models",
        mock_get_user_models,
    )

    response = client.get("/models")

    assert response.status_code == 200
    assert response.json() == []


def test_list_models_user_isolation(
    test_client,
    monkeypatch,
):
    client, user_id, db = test_client

    authenticated_user_id = user_id
    another_user_id = uuid.uuid4()

    own_model = create_model(
        authenticated_user_id,
        name="My Model",
    )

    def mock_get_user_models(db, user_id):
        assert user_id == authenticated_user_id
        return [own_model]

    monkeypatch.setattr(
        models_api,
        "get_user_models",
        mock_get_user_models,
    )

    response = client.get("/models")

    assert response.status_code == 200

    data = response.json()

    assert len(data) == 1
    assert data[0]["name"] == "My Model"
    assert data[0]["user_id"] == str(authenticated_user_id)

    assert data[0]["user_id"] != str(another_user_id)

def test_get_model_details_success(
    test_client,
    monkeypatch,
):
    client, user_id, db = test_client

    model = create_model(
        user_id,
        name="My Prediction Model",
    )

    def mock_get_user_model(db, model_id, user_id):
        assert model_id == model.id
        assert user_id == authenticated_user_id
        return model

    authenticated_user_id = user_id

    monkeypatch.setattr(
        models_api,
        "get_user_model",
        mock_get_user_model,
    )

    response = client.get(
        f"/models/{model.id}"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["id"] == str(model.id)
    assert data["user_id"] == str(user_id)
    assert data["name"] == "My Prediction Model"
    assert data["integration_type"] == "file"
    assert data["registration_status"] == "Active"


def test_get_model_details_not_found(
    test_client,
    monkeypatch,
):
    client, user_id, db = test_client

    model_id = uuid.uuid4()

    def mock_get_user_model(db, model_id, user_id):
        return None

    monkeypatch.setattr(
        models_api,
        "get_user_model",
        mock_get_user_model,
    )

    response = client.get(
        f"/models/{model_id}"
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Model not found"


def test_get_model_details_user_isolation(
    test_client,
    monkeypatch,
):
    client, user_id, db = test_client

    another_user_id = uuid.uuid4()

    model_id = uuid.uuid4()

    def mock_get_user_model(db, model_id, user_id):
        assert user_id == authenticated_user_id
        return None

    authenticated_user_id = user_id

    monkeypatch.setattr(
        models_api,
        "get_user_model",
        mock_get_user_model,
    )

    response = client.get(
        f"/models/{model_id}"
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Model not found"
def create_model_version(model_id, **overrides):
    version_data = {
        "id": uuid.uuid4(),
        "model_id": model_id,
        "version_number": 1,
        "version_name": "Initial Version",
        "algorithm": "Random Forest",
        "preprocessing_config": None,
        "metrics": None,
        "version_status": "Active",
        "created_at": datetime.now(timezone.utc),
        "promoted_at": datetime.now(timezone.utc),
    }

    version_data.update(overrides)

    return SimpleNamespace(**version_data)


def test_list_model_versions_success(
    test_client,
    monkeypatch,
):
    client, user_id, db = test_client

    model_id = uuid.uuid4()

    version_one = create_model_version(
        model_id,
        version_number=1,
    )

    version_two = create_model_version(
        model_id,
        version_number=2,
        version_status="Candidate",
    )

    def mock_get_model_versions(db, model_id, user_id):
        assert model_id == requested_model_id
        assert user_id == authenticated_user_id
        return [version_two, version_one]

    requested_model_id = model_id
    authenticated_user_id = user_id

    monkeypatch.setattr(
        models_api,
        "get_model_versions",
        mock_get_model_versions,
    )

    response = client.get(
        f"/models/{model_id}/versions"
    )

    assert response.status_code == 200

    data = response.json()

    assert len(data) == 2
    assert data[0]["version_number"] == 2
    assert data[1]["version_number"] == 1

    assert "model_file_path" not in data[0]


def test_list_model_versions_empty(
    test_client,
    monkeypatch,
):
    client, user_id, db = test_client

    def mock_get_model_versions(db, model_id, user_id):
        assert user_id == authenticated_user_id
        return []

    authenticated_user_id = user_id

    monkeypatch.setattr(
        models_api,
        "get_model_versions",
        mock_get_model_versions,
    )

    response = client.get(
        f"/models/{uuid.uuid4()}/versions"
    )

    assert response.status_code == 200
    assert response.json() == []


def test_list_model_versions_user_isolation(
    test_client,
    monkeypatch,
):
    client, user_id, db = test_client

    another_user_id = uuid.uuid4()
    model_id = uuid.uuid4()

    def mock_get_model_versions(db, model_id, user_id):
        assert user_id == authenticated_user_id
        return []

    authenticated_user_id = user_id

    monkeypatch.setattr(
        models_api,
        "get_model_versions",
        mock_get_model_versions,
    )

    response = client.get(
        f"/models/{model_id}/versions"
    )

    assert response.status_code == 200
    assert response.json() == []

def test_get_model_version_details_success(
    test_client,
    monkeypatch,
):
    client, user_id, db = test_client

    model_id = uuid.uuid4()
    version = create_model_version(
        model_id,
        version_number=2,
        version_status="Candidate",
    )

    def mock_get_model_version(
        db,
        model_id,
        version_id,
        user_id,
    ):
        assert model_id == requested_model_id
        assert version_id == requested_version_id
        assert user_id == authenticated_user_id
        return version

    requested_model_id = model_id
    requested_version_id = version.id
    authenticated_user_id = user_id

    monkeypatch.setattr(
        models_api,
        "get_model_version",
        mock_get_model_version,
    )

    response = client.get(
        f"/models/{model_id}/versions/{version.id}"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["id"] == str(version.id)
    assert data["model_id"] == str(model_id)
    assert data["version_number"] == 2
    assert data["version_status"] == "Candidate"
    assert "model_file_path" not in data


def test_get_model_version_details_not_found(
    test_client,
    monkeypatch,
):
    client, user_id, db = test_client

    model_id = uuid.uuid4()
    version_id = uuid.uuid4()

    def mock_get_model_version(
        db,
        model_id,
        version_id,
        user_id,
    ):
        return None

    monkeypatch.setattr(
        models_api,
        "get_model_version",
        mock_get_model_version,
    )

    response = client.get(
        f"/models/{model_id}/versions/{version_id}"
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Model version not found"


def test_get_model_version_details_user_isolation(
    test_client,
    monkeypatch,
):
    client, user_id, db = test_client

    another_user_id = uuid.uuid4()
    model_id = uuid.uuid4()
    version_id = uuid.uuid4()

    def mock_get_model_version(
        db,
        model_id,
        version_id,
        user_id,
    ):
        assert user_id == authenticated_user_id
        return None

    authenticated_user_id = user_id

    monkeypatch.setattr(
        models_api,
        "get_model_version",
        mock_get_model_version,
    )

    response = client.get(
        f"/models/{model_id}/versions/{version_id}"
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Model version not found"

def test_upload_model_version_success(
    test_client,
    monkeypatch,
):
    client, user_id, db = test_client

    model_id = uuid.uuid4()
    model = create_model(user_id, id=model_id)

    version = create_model_version(
        model_id,
        version_number=2,
        version_name="Improved Model",
        version_status="Candidate",
    )

    async def mock_save_uploaded_model(file, user_id):
        assert user_id == authenticated_user_id
        return "uploads/models/test/model_v2.pkl", 2048

    def mock_get_user_model(db, model_id, user_id):
        assert model_id == requested_model_id
        assert user_id == authenticated_user_id
        return model

    def mock_create_model_version(
        db,
        model_id,
        user_id,
        model_file_path,
        version_name,
    ):
        assert model_file_path == "uploads/models/test/model_v2.pkl"
        assert version_name == "Improved Model"
        return version

    authenticated_user_id = user_id
    requested_model_id = model_id

    monkeypatch.setattr(
        models_api.model_file_service,
        "save_uploaded_model",
        mock_save_uploaded_model,
    )
    monkeypatch.setattr(
        models_api,
        "get_user_model",
        mock_get_user_model,
    )
    monkeypatch.setattr(
        models_api,
        "create_model_version",
        mock_create_model_version,
    )

    response = client.post(
        f"/models/{model_id}/versions",
        data={"version_name": "Improved Model"},
        files={
            "file": (
                "model.pkl",
                b"fake model content",
                "application/octet-stream",
            )
        },
    )

    assert response.status_code == 201

    data = response.json()

    assert data["model_id"] == str(model_id)
    assert data["version_number"] == 2
    assert data["version_name"] == "Improved Model"
    assert data["version_status"] == "Candidate"
    assert "model_file_path" not in data

def test_upload_model_version_model_not_found(
    test_client,
    monkeypatch,
):
    client, user_id, db = test_client

    upload_called = False

    async def mock_save_uploaded_model(file, user_id):
        nonlocal upload_called
        upload_called = True

    monkeypatch.setattr(
        models_api,
        "get_user_model",
        lambda **kwargs: None,
    )

    monkeypatch.setattr(
        models_api.model_file_service,
        "save_uploaded_model",
        mock_save_uploaded_model,
    )

    response = client.post(
        f"/models/{uuid.uuid4()}/versions",
        files={
            "file": (
                "model.pkl",
                b"fake model content",
                "application/octet-stream",
            )
        },
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Model not found"
    assert upload_called is False

def test_upload_model_version_model_not_found(
    test_client,
    monkeypatch,
):
    client, user_id, db = test_client

    upload_called = False

    async def mock_save_uploaded_model(file, user_id):
        nonlocal upload_called
        upload_called = True

    monkeypatch.setattr(
        models_api,
        "get_user_model",
        lambda **kwargs: None,
    )

    monkeypatch.setattr(
        models_api.model_file_service,
        "save_uploaded_model",
        mock_save_uploaded_model,
    )

    response = client.post(
        f"/models/{uuid.uuid4()}/versions",
        files={
            "file": (
                "model.pkl",
                b"fake model content",
                "application/octet-stream",
            )
        },
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Model not found"
    assert upload_called is False 

def test_upload_model_version_api_model_rejected(
    test_client,
    monkeypatch,
):
    client, user_id, db = test_client

    model = create_model(
        user_id,
        integration_type="api",
    )

    upload_called = False

    async def mock_save_uploaded_model(file, user_id):
        nonlocal upload_called
        upload_called = True

    monkeypatch.setattr(
        models_api,
        "get_user_model",
        lambda **kwargs: model,
    )

    monkeypatch.setattr(
        models_api.model_file_service,
        "save_uploaded_model",
        mock_save_uploaded_model,
    )

    response = client.post(
        f"/models/{model.id}/versions",
        files={
            "file": (
                "model.pkl",
                b"fake model content",
                "application/octet-stream",
            )
        },
    )

    assert response.status_code == 400
    assert upload_called is False

def test_upload_model_version_invalid_file(
    test_client,
    monkeypatch,
):
    client, user_id, db = test_client

    model = create_model(user_id)

    async def mock_save_uploaded_model(file, user_id):
        raise ValueError("Only PKL and Joblib model files are supported")

    monkeypatch.setattr(
        models_api,
        "get_user_model",
        lambda **kwargs: model,
    )

    monkeypatch.setattr(
        models_api.model_file_service,
        "save_uploaded_model",
        mock_save_uploaded_model,
    )

    response = client.post(
        f"/models/{model.id}/versions",
        files={
            "file": (
                "model.txt",
                b"invalid content",
                "text/plain",
            )
        },
    )

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "Only PKL and Joblib model files are supported"
    )

def test_upload_model_version_database_failure(
    test_client,
    monkeypatch,
):
    client, user_id, db = test_client

    model = create_model(user_id)
    saved_file_path = "uploads/models/test/model_v2.pkl"
    deleted_files = []

    async def mock_save_uploaded_model(file, user_id):
        return saved_file_path, 2048

    def mock_create_model_version(**kwargs):
        raise RuntimeError("Database failure")

    def mock_delete_uploaded_model(file_path, user_id):
        deleted_files.append((file_path, user_id))

    monkeypatch.setattr(
        models_api,
        "get_user_model",
        lambda **kwargs: model,
    )

    monkeypatch.setattr(
        models_api.model_file_service,
        "save_uploaded_model",
        mock_save_uploaded_model,
    )

    monkeypatch.setattr(
        models_api,
        "create_model_version",
        mock_create_model_version,
    )

    monkeypatch.setattr(
        models_api.model_file_service,
        "delete_uploaded_model",
        mock_delete_uploaded_model,
    )

    response = client.post(
        f"/models/{model.id}/versions",
        files={
            "file": (
                "model.pkl",
                b"fake model content",
                "application/octet-stream",
            )
        },
    )

    assert response.status_code == 500
    assert response.json()["detail"] == (
        "Model version registration failed"
    )

    assert deleted_files == [
        (saved_file_path, user_id)
    ]

def test_promote_model_version_success(
    test_client,
    monkeypatch,
):
    client, user_id, db = test_client

    model_id = uuid.uuid4()
    version_id = uuid.uuid4()

    version = create_model_version(
        model_id,
        version_number=2,
        version_status="Active",
    )

    def mock_promote_model_version(
        db,
        model_id,
        version_id,
        user_id,
    ):
        assert model_id == requested_model_id
        assert version_id == requested_version_id
        assert user_id == authenticated_user_id

        return version

    authenticated_user_id = user_id
    requested_model_id = model_id
    requested_version_id = version_id

    monkeypatch.setattr(
        models_api,
        "promote_model_version",
        mock_promote_model_version,
    )

    response = client.post(
        f"/models/{model_id}/versions/{version_id}/promote"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["model_id"] == str(model_id)
    assert data["version_number"] == 2
    assert data["version_status"] == "Active"

def test_reject_model_version_success(
    test_client,
    monkeypatch,
):
    client, user_id, db = test_client

    model_id = uuid.uuid4()
    version_id = uuid.uuid4()

    version = create_model_version(
        model_id,
        version_number=2,
        version_status="Rejected",
    )

    def mock_reject_model_version(
        db,
        model_id,
        version_id,
        user_id,
    ):
        assert model_id == requested_model_id
        assert version_id == requested_version_id
        assert user_id == authenticated_user_id

        return version

    authenticated_user_id = user_id
    requested_model_id = model_id
    requested_version_id = version_id

    monkeypatch.setattr(
        models_api,
        "reject_model_version",
        mock_reject_model_version,
    )

    response = client.post(
        f"/models/{model_id}/versions/{version_id}/reject"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["model_id"] == str(model_id)
    assert data["version_number"] == 2
    assert data["version_status"] == "Rejected"

def test_promote_model_version_model_not_found(
    test_client,
    monkeypatch,
):
    client, user_id, db = test_client

    def mock_promote_model_version(**kwargs):
        raise ValueError("Model not found")

    monkeypatch.setattr(
        models_api,
        "promote_model_version",
        mock_promote_model_version,
    )

    response = client.post(
        f"/models/{uuid.uuid4()}/versions/{uuid.uuid4()}/promote"
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Model not found"

def test_promote_model_version_invalid_status(
    test_client,
    monkeypatch,
):
    client, user_id, db = test_client

    def mock_promote_model_version(**kwargs):
        raise ValueError(
            "Only Candidate or Rejected versions can be promoted"
        )

    monkeypatch.setattr(
        models_api,
        "promote_model_version",
        mock_promote_model_version,
    )

    response = client.post(
        f"/models/{uuid.uuid4()}/versions/{uuid.uuid4()}/promote"
    )

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "Only Candidate or Rejected versions can be promoted"
    )
def test_reject_model_version_model_not_found(
    test_client,
    monkeypatch,
):
    client, user_id, db = test_client

    def mock_reject_model_version(**kwargs):
        raise ValueError("Model not found")

    monkeypatch.setattr(
        models_api,
        "reject_model_version",
        mock_reject_model_version,
    )

    response = client.post(
        f"/models/{uuid.uuid4()}/versions/{uuid.uuid4()}/reject"
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Model not found"

def test_reject_model_version_invalid_status(
    test_client,
    monkeypatch,
):
    client, user_id, db = test_client

    def mock_reject_model_version(**kwargs):
        raise ValueError(
            "Only Candidate versions can be rejected"
        )

    monkeypatch.setattr(
        models_api,
        "reject_model_version",
        mock_reject_model_version,
    )

    response = client.post(
        f"/models/{uuid.uuid4()}/versions/{uuid.uuid4()}/reject"
    )

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "Only Candidate versions can be rejected"
    )

def test_promote_model_version_database_failure(
    test_client,
    monkeypatch,
):
    client, user_id, db = test_client

    def mock_promote_model_version(**kwargs):
        raise RuntimeError("Database connection failed")

    monkeypatch.setattr(
        models_api,
        "promote_model_version",
        mock_promote_model_version,
    )

    response = client.post(
        f"/models/{uuid.uuid4()}/versions/{uuid.uuid4()}/promote"
    )

    assert response.status_code == 500
    assert response.json()["detail"] == (
        "Model version promotion failed"
    )

def test_reject_model_version_database_failure(
    test_client,
    monkeypatch,
):
    client, user_id, db = test_client

    def mock_reject_model_version(**kwargs):
        raise RuntimeError("Database connection failed")

    monkeypatch.setattr(
        models_api,
        "reject_model_version",
        mock_reject_model_version,
    )

    response = client.post(
        f"/models/{uuid.uuid4()}/versions/{uuid.uuid4()}/reject"
    )

    assert response.status_code == 500
    assert response.json()["detail"] == (
        "Model version rejection failed"
    )
def test_promote_model_version_user_isolation(
    test_client,
    monkeypatch,
):
    client, user_id, db = test_client

    another_user_id = uuid.uuid4()
    model_id = uuid.uuid4()
    version_id = uuid.uuid4()

    def mock_promote_model_version(
        db,
        model_id,
        version_id,
        user_id,
    ):
        assert user_id != another_user_id
        assert user_id == authenticated_user_id

        raise ValueError("Model not found")

    authenticated_user_id = user_id

    monkeypatch.setattr(
        models_api,
        "promote_model_version",
        mock_promote_model_version,
    )

    response = client.post(
        f"/models/{model_id}/versions/{version_id}/promote"
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Model not found"

def test_reject_model_version_user_isolation(
    test_client,
    monkeypatch,
):
    client, user_id, db = test_client

    another_user_id = uuid.uuid4()
    model_id = uuid.uuid4()
    version_id = uuid.uuid4()

    def mock_reject_model_version(
        db,
        model_id,
        version_id,
        user_id,
    ):
        assert user_id != another_user_id
        assert user_id == authenticated_user_id

        raise ValueError("Model not found")

    authenticated_user_id = user_id

    monkeypatch.setattr(
        models_api,
        "reject_model_version",
        mock_reject_model_version,
    )

    response = client.post(
        f"/models/{model_id}/versions/{version_id}/reject"
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Model not found"