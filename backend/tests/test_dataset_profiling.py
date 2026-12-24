
import uuid
from types import SimpleNamespace

import pytest
from openpyxl import Workbook
from fastapi.testclient import TestClient

from app.api import datasets as datasets_api
from app.main import app
from app.api.deps import get_current_user
from app.database.session import get_db
from app.services import file_service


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

    monkeypatch.setattr(
        file_service,
        "STORAGE_ROOT",
        tmp_path,
    )

    app.dependency_overrides[get_current_user] = (
        lambda: current_user
    )

    def override_get_db():
        yield None

    app.dependency_overrides[get_db] = override_get_db

    client = TestClient(app)

    yield client, user_id, user_directory

    app.dependency_overrides.clear()


def test_profile_csv_success(test_client, monkeypatch):
    client, user_id, user_directory = test_client

    test_file = user_directory / "data.csv"

    test_file.write_text(
    "id,name,age\n"
    "1,John,25\n"
    "2,Alex,30\n"
    "1,John,25\n",
    encoding="utf-8",
)

    dataset = SimpleNamespace(
        id=uuid.uuid4(),
        user_id=user_id,
        file_name="original.csv",
        file_path=str(test_file),
        file_type="csv",
    )

    monkeypatch.setattr(
        datasets_api,
        "get_user_dataset",
        lambda **kwargs: dataset,
    )

    response = client.get(
        f"/datasets/{dataset.id}/profile"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["dataset_id"] == str(dataset.id)
    assert data["file_name"] == "original.csv"
    assert data["file_type"] == "csv"

    assert data["total_rows"] == 3
    assert data["total_columns"] == 3
    assert data["duplicate_rows"] == 1

    assert len(data["columns"]) == 3

    age_column = next(
        column
        for column in data["columns"]
        if column["name"] == "age"
    )

    assert age_column["statistics"]["mean"] == pytest.approx(
        26.67,
        abs=0.01,
    )


def test_profile_xlsx_success(test_client, monkeypatch):
    client, user_id, user_directory = test_client

    test_file = user_directory / "data.xlsx"

    workbook = Workbook()
    worksheet = workbook.active

    worksheet.append(["id", "name", "age"])
    worksheet.append([1, "John", 25])
    worksheet.append([2, "Alex", 30])

    workbook.save(test_file)
    workbook.close()

    dataset = SimpleNamespace(
        id=uuid.uuid4(),
        user_id=user_id,
        file_name="original.xlsx",
        file_path=str(test_file),
        file_type="xlsx",
    )

    monkeypatch.setattr(
        datasets_api,
        "get_user_dataset",
        lambda **kwargs: dataset,
    )

    response = client.get(
        f"/datasets/{dataset.id}/profile"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["dataset_id"] == str(dataset.id)
    assert data["file_type"] == "xlsx"
    assert data["total_rows"] == 2
    assert data["total_columns"] == 3
    assert data["duplicate_rows"] == 0
    assert len(data["columns"]) == 3


def test_profile_missing_file(test_client, monkeypatch):
    client, user_id, user_directory = test_client

    test_file = user_directory / "missing.csv"

    dataset = SimpleNamespace(
        id=uuid.uuid4(),
        user_id=user_id,
        file_name="missing.csv",
        file_path=str(test_file),
        file_type="csv",
    )

    monkeypatch.setattr(
        datasets_api,
        "get_user_dataset",
        lambda **kwargs: dataset,
    )

    response = client.get(
        f"/datasets/{dataset.id}/profile"
    )

    assert response.status_code == 404


def test_profile_dataset_without_file(test_client, monkeypatch):
    client, user_id, user_directory = test_client

    dataset = SimpleNamespace(
        id=uuid.uuid4(),
        user_id=user_id,
        file_name=None,
        file_path=None,
        file_type=None,
    )

    monkeypatch.setattr(
        datasets_api,
        "get_user_dataset",
        lambda **kwargs: dataset,
    )

    response = client.get(
        f"/datasets/{dataset.id}/profile"
    )

    assert response.status_code == 404


def test_profile_another_users_dataset(test_client, monkeypatch):
    client, user_id, user_directory = test_client

    dataset_id = uuid.uuid4()

    def mock_get_user_dataset(**kwargs):
        assert kwargs["user_id"] == user_id
        assert kwargs["dataset_id"] == dataset_id
        return None

    monkeypatch.setattr(
        datasets_api,
        "get_user_dataset",
        mock_get_user_dataset,
    )

    response = client.get(
        f"/datasets/{dataset_id}/profile"
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Dataset not found"


def test_profile_directory_traversal(test_client, monkeypatch):
    client, user_id, user_directory = test_client

    another_user_id = uuid.uuid4()

    another_user_directory = (
        user_directory.parent / str(another_user_id)
    )

    another_user_directory.mkdir()

    secret_file = another_user_directory / "secret.csv"

    secret_file.write_text(
        "secret,data\n"
        "1,confidential\n",
        encoding="utf-8",
    )

    traversal_path = (
        user_directory
        / ".."
        / str(another_user_id)
        / "secret.csv"
    )

    dataset = SimpleNamespace(
        id=uuid.uuid4(),
        user_id=user_id,
        file_name="secret.csv",
        file_path=str(traversal_path),
        file_type="csv",
    )

    monkeypatch.setattr(
        datasets_api,
        "get_user_dataset",
        lambda **kwargs: dataset,
    )

    response = client.get(
        f"/datasets/{dataset.id}/profile"
    )

    assert response.status_code == 404


def test_profile_unsupported_file_type(test_client, monkeypatch):
    client, user_id, user_directory = test_client

    test_file = user_directory / "data.json"

    test_file.write_text(
        '{"name": "John"}',
        encoding="utf-8",
    )

    dataset = SimpleNamespace(
        id=uuid.uuid4(),
        user_id=user_id,
        file_name="data.json",
        file_path=str(test_file),
        file_type="json",
    )

    monkeypatch.setattr(
        datasets_api,
        "get_user_dataset",
        lambda **kwargs: dataset,
    )

    response = client.get(
        f"/datasets/{dataset.id}/profile"
    )

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "Unsupported dataset file type"
    )


def test_profile_invalid_csv(test_client, monkeypatch):
    client, user_id, user_directory = test_client

    test_file = user_directory / "empty.csv"

    test_file.write_text(
        "",
        encoding="utf-8",
    )

    dataset = SimpleNamespace(
        id=uuid.uuid4(),
        user_id=user_id,
        file_name="empty.csv",
        file_path=str(test_file),
        file_type="csv",
    )

    monkeypatch.setattr(
        datasets_api,
        "get_user_dataset",
        lambda **kwargs: dataset,
    )

    response = client.get(
        f"/datasets/{dataset.id}/profile"
    )

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "Unable to profile CSV file"
    )

def test_profile_unauthenticated_access(test_client):
    client, user_id, user_directory = test_client

    # Remove the authenticated-user override.
    app.dependency_overrides.pop(get_current_user)

    response = client.get(
        f"/datasets/{uuid.uuid4()}/profile"
    )

    assert response.status_code == 401
