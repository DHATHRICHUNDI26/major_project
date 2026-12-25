
import uuid
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from app.api import datasets as datasets_api
from app.api.deps import get_current_user
from app.database.session import get_db
from app.main import app
from app.models.dataset_version import DatasetVersion


@pytest.fixture
def test_client(monkeypatch):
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


def create_version(
    dataset_id,
    user_id,
    version_number,
):
    return SimpleNamespace(
        id=uuid.uuid4(),
        dataset_id=dataset_id,
        version_number=version_number,
        file_size=1024,
        row_count=100,
        column_count=5,
        schema_info={
            "file_type": "csv",
            "preprocessing_summary": {},
        },
        target_column="target",
        uploaded_by=user_id,
    )


def test_list_dataset_versions_success(
    test_client,
    monkeypatch,
):
    client, user_id, db = test_client

    dataset_id = uuid.uuid4()

    dataset = SimpleNamespace(
        id=dataset_id,
        user_id=user_id,
    )

    monkeypatch.setattr(
        datasets_api,
        "get_user_dataset",
        lambda **kwargs: dataset,
    )

    version_two = create_version(
        dataset_id,
        user_id,
        2,
    )

    version_one = create_version(
        dataset_id,
        user_id,
        1,
    )

    query = db.query.return_value
    query.filter.return_value = query
    query.order_by.return_value = query
    query.all.return_value = [
        version_two,
        version_one,
    ]

    response = client.get(
        f"/datasets/{dataset_id}/versions"
    )

    assert response.status_code == 200

    data = response.json()

    assert len(data) == 2
    assert data[0]["version_number"] == 2
    assert data[1]["version_number"] == 1

    assert data[0]["dataset_id"] == str(dataset_id)
    assert data[1]["dataset_id"] == str(dataset_id)

    db.query.assert_called_once_with(DatasetVersion)


def test_list_dataset_versions_empty(
    test_client,
    monkeypatch,
):
    client, user_id, db = test_client

    dataset_id = uuid.uuid4()

    dataset = SimpleNamespace(
        id=dataset_id,
        user_id=user_id,
    )

    monkeypatch.setattr(
        datasets_api,
        "get_user_dataset",
        lambda **kwargs: dataset,
    )

    query = db.query.return_value
    query.filter.return_value = query
    query.order_by.return_value = query
    query.all.return_value = []

    response = client.get(
        f"/datasets/{dataset_id}/versions"
    )

    assert response.status_code == 200
    assert response.json() == []


def test_list_dataset_versions_dataset_not_found(
    test_client,
    monkeypatch,
):
    client, user_id, db = test_client

    dataset_id = uuid.uuid4()

    monkeypatch.setattr(
        datasets_api,
        "get_user_dataset",
        lambda **kwargs: None,
    )

    response = client.get(
        f"/datasets/{dataset_id}/versions"
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Dataset not found"

    db.query.assert_not_called()

def test_get_dataset_version_success(
    test_client,
    monkeypatch,
):
    client, user_id, db = test_client

    dataset_id = uuid.uuid4()
    version_id = uuid.uuid4()

    dataset = SimpleNamespace(
        id=dataset_id,
        user_id=user_id,
    )

    version = SimpleNamespace(
        id=version_id,
        dataset_id=dataset_id,
        version_number=1,
        file_size=1024,
        row_count=100,
        column_count=5,
        schema_info={"file_type": "csv"},
        target_column="target",
        uploaded_by=user_id,
    )

    monkeypatch.setattr(
        datasets_api,
        "get_user_dataset",
        lambda **kwargs: dataset,
    )

    query = db.query.return_value
    query.filter.return_value = query
    query.first.return_value = version

    response = client.get(
        f"/datasets/{dataset_id}/versions/{version_id}"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["id"] == str(version_id)
    assert data["dataset_id"] == str(dataset_id)
    assert data["version_number"] == 1
    assert data["file_size"] == 1024


def test_get_dataset_version_not_found(
    test_client,
    monkeypatch,
):
    client, user_id, db = test_client

    dataset_id = uuid.uuid4()
    version_id = uuid.uuid4()

    dataset = SimpleNamespace(
        id=dataset_id,
        user_id=user_id,
    )

    monkeypatch.setattr(
        datasets_api,
        "get_user_dataset",
        lambda **kwargs: dataset,
    )

    query = db.query.return_value
    query.filter.return_value = query
    query.first.return_value = None

    response = client.get(
        f"/datasets/{dataset_id}/versions/{version_id}"
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Dataset version not found"


def test_get_dataset_version_dataset_not_found(
    test_client,
    monkeypatch,
):
    client, user_id, db = test_client

    dataset_id = uuid.uuid4()
    version_id = uuid.uuid4()

    monkeypatch.setattr(
        datasets_api,
        "get_user_dataset",
        lambda **kwargs: None,
    )

    response = client.get(
        f"/datasets/{dataset_id}/versions/{version_id}"
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Dataset not found"

    db.query.assert_not_called()
def test_download_dataset_version_success(
    test_client,
    monkeypatch,
    tmp_path,
):
    client, user_id, db = test_client

    dataset_id = uuid.uuid4()
    version_id = uuid.uuid4()

    user_directory = tmp_path / str(user_id)
    user_directory.mkdir()

    version_file = user_directory / "processed.csv"
    version_file.write_text(
        "age,score\n25,90\n30,85\n",
        encoding="utf-8",
    )

    dataset = SimpleNamespace(
        id=dataset_id,
        user_id=user_id,
    )

    version = SimpleNamespace(
        id=version_id,
        dataset_id=dataset_id,
        uploaded_by=user_id,
        file_path=str(version_file),
        schema_info={"file_name": "processed.csv"},
    )

    monkeypatch.setattr(
        datasets_api,
        "get_user_dataset",
        lambda **kwargs: dataset,
    )

    monkeypatch.setattr(
        datasets_api.file_service,
        "STORAGE_ROOT",
        tmp_path,
    )

    query = db.query.return_value
    query.filter.return_value = query
    query.first.return_value = version

    response = client.get(
        f"/datasets/{dataset_id}/versions/{version_id}/download"
    )

    assert response.status_code == 200
    assert response.content.replace(b"\r\n", b"\n") == (
    b"age,score\n25,90\n30,85\n"
)
    assert "processed.csv" in response.headers["content-disposition"]


def test_download_dataset_version_not_found(
    test_client,
    monkeypatch,
):
    client, user_id, db = test_client

    dataset_id = uuid.uuid4()
    version_id = uuid.uuid4()

    dataset = SimpleNamespace(
        id=dataset_id,
        user_id=user_id,
    )

    monkeypatch.setattr(
        datasets_api,
        "get_user_dataset",
        lambda **kwargs: dataset,
    )

    query = db.query.return_value
    query.filter.return_value = query
    query.first.return_value = None

    response = client.get(
        f"/datasets/{dataset_id}/versions/{version_id}/download"
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Dataset version not found"


def test_download_dataset_version_file_not_found(
    test_client,
    monkeypatch,
    tmp_path,
):
    client, user_id, db = test_client

    dataset_id = uuid.uuid4()
    version_id = uuid.uuid4()

    user_directory = tmp_path / str(user_id)
    user_directory.mkdir()

    missing_file = user_directory / "missing.csv"

    dataset = SimpleNamespace(
        id=dataset_id,
        user_id=user_id,
    )

    version = SimpleNamespace(
        id=version_id,
        dataset_id=dataset_id,
        uploaded_by=user_id,
        file_path=str(missing_file),
        schema_info={"file_name": "missing.csv"},
    )

    monkeypatch.setattr(
        datasets_api,
        "get_user_dataset",
        lambda **kwargs: dataset,
    )

    monkeypatch.setattr(
        datasets_api.file_service,
        "STORAGE_ROOT",
        tmp_path,
    )

    query = db.query.return_value
    query.filter.return_value = query
    query.first.return_value = version

    response = client.get(
        f"/datasets/{dataset_id}/versions/{version_id}/download"
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Dataset version file not found"


def test_download_dataset_version_outside_user_directory(
    test_client,
    monkeypatch,
    tmp_path,
):
    client, user_id, db = test_client

    dataset_id = uuid.uuid4()
    version_id = uuid.uuid4()

    outside_file = tmp_path / "outside.csv"
    outside_file.write_text(
        "age,score\n25,90\n",
        encoding="utf-8",
    )

    dataset = SimpleNamespace(
        id=dataset_id,
        user_id=user_id,
    )

    version = SimpleNamespace(
        id=version_id,
        dataset_id=dataset_id,
        uploaded_by=user_id,
        file_path=str(outside_file),
        schema_info={"file_name": "outside.csv"},
    )

    monkeypatch.setattr(
        datasets_api,
        "get_user_dataset",
        lambda **kwargs: dataset,
    )

    monkeypatch.setattr(
        datasets_api.file_service,
        "STORAGE_ROOT",
        tmp_path / "storage",
    )

    query = db.query.return_value
    query.filter.return_value = query
    query.first.return_value = version

    response = client.get(
        f"/datasets/{dataset_id}/versions/{version_id}/download"
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Dataset version file not found"