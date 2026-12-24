
import uuid

import pytest

from fastapi.testclient import TestClient
from types import SimpleNamespace

from app.api import datasets as datasets_api
from app.main import app
from app.api.deps import get_current_user
from app.database.session import get_db
from app.services import file_service
from fastapi import HTTPException
@pytest.fixture
def test_client(tmp_path, monkeypatch):
    user_id = uuid.uuid4()

    user_directory = tmp_path / str(user_id)
    user_directory.mkdir()

    current_user = type(
        "MockUser",
        (),
        {
            "id": user_id,
            "is_active": True,
        },
    )()

    # Use temporary storage instead of actual application storage.
    monkeypatch.setattr(
        file_service,
        "STORAGE_ROOT",
        tmp_path,
    )

    # Override authenticated user.
    app.dependency_overrides[get_current_user] = (
        lambda: current_user
    )

    # Override database dependency.
    def override_get_db():
        yield None

    app.dependency_overrides[get_db] = override_get_db
    

    client = TestClient(app)

    yield client, user_id, user_directory

    app.dependency_overrides.clear()

def test_download_dataset_file_success(test_client, monkeypatch):
    client, user_id, user_directory = test_client

    # Create a physical CSV file.
    test_file = user_directory / "stored-file.csv"
    test_file.write_text("id,name\n1,John\n")

    # Mock dataset.
    dataset = SimpleNamespace(
        id=uuid.uuid4(),
        user_id=user_id,
        file_name="original.csv",
        file_path=str(test_file),
    )

    # Mock dataset ownership lookup.
    monkeypatch.setattr(
        datasets_api,
        "get_user_dataset",
        lambda **kwargs: dataset,
    )

    # Request file download.
    response = client.get(
        f"/datasets/{dataset.id}/download"
    )

    # Verify HTTP response.
    assert response.status_code == 200

    # Verify downloaded content.
    assert response.content ==  b"id,name\r\n1,John\r\n"

    # Verify original filename.
    assert "original.csv" in response.headers["content-disposition"]
def test_download_dataset_file_missing(test_client, monkeypatch):
    client, user_id, user_directory = test_client

    # Define a file path without creating the physical file.
    test_file = user_directory / "missing-file.csv"

    # Mock dataset with existing file metadata.
    dataset = SimpleNamespace(
        id=uuid.uuid4(),
        user_id=user_id,
        file_name="original.csv",
        file_path=str(test_file),
    )

    # Mock dataset ownership lookup.
    monkeypatch.setattr(
        datasets_api,
        "get_user_dataset",
        lambda **kwargs: dataset,
    )

    # Request file download.
    response = client.get(
        f"/datasets/{dataset.id}/download"
    )

    # Verify missing file response.
    assert response.status_code == 404
def test_download_dataset_without_file(test_client, monkeypatch):
    client, user_id, user_directory = test_client

    dataset = SimpleNamespace(
        id=uuid.uuid4(),
        user_id=user_id,
        file_name=None,
        file_path=None,
    )

    monkeypatch.setattr(
        datasets_api,
        "get_user_dataset",
        lambda **kwargs: dataset,
    )

    response = client.get(
        f"/datasets/{dataset.id}/download"
    )

    assert response.status_code == 404
def test_download_another_users_dataset(test_client, monkeypatch):
    client, user_id, user_directory = test_client

    another_user_id = uuid.uuid4()

    dataset = SimpleNamespace(
        id=uuid.uuid4(),
        user_id=another_user_id,
        file_name="secret.csv",
        file_path=str(
            user_directory / "secret.csv"
        ),
    )

    def mock_get_user_dataset(**kwargs):
        raise HTTPException(
            status_code=404,
            detail="Dataset not found",
        )

    monkeypatch.setattr(
        datasets_api,
        "get_user_dataset",
        mock_get_user_dataset,
    )

    response = client.get(
        f"/datasets/{dataset.id}/download"
    )

    assert response.status_code == 404
def test_download_file_directory_traversal(test_client, monkeypatch):
    client, user_id, user_directory = test_client

    another_user_id = uuid.uuid4()

    another_user_directory = (
        user_directory.parent / str(another_user_id)
    )
    another_user_directory.mkdir()

    secret_file = another_user_directory / "secret.csv"
    secret_file.write_text("secret,data\n1,confidential\n")

    traversal_path = (
        user_directory / ".." /
        str(another_user_id) / "secret.csv"
    )

    dataset = SimpleNamespace(
        id=uuid.uuid4(),
        user_id=user_id,
        file_name="secret.csv",
        file_path=str(traversal_path),
    )

    monkeypatch.setattr(
        datasets_api,
        "get_user_dataset",
        lambda **kwargs: dataset,
    )

    response = client.get(
        f"/datasets/{dataset.id}/download"
    )

    assert response.status_code == 404