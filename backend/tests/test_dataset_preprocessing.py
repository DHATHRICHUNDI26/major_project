
import uuid
from types import SimpleNamespace

import pandas as pd
import pytest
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


def create_dataset(user_id, user_directory, dataframe=None):
    """Create a temporary CSV dataset for API tests."""

    dataset_id = uuid.uuid4()

    test_file = user_directory / "dataset.csv"

    if dataframe is None:
        dataframe = pd.DataFrame({
            "age": [20, 30, None, 40],
            "city": ["A", "B", "A", "C"],
            "salary": [20000, 30000, 25000, 40000],
            "target": [0, 1, 0, 1],
        })

    dataframe.to_csv(
        test_file,
        index=False,
    )

    dataset = SimpleNamespace(
        id=dataset_id,
        user_id=user_id,
        file_name="dataset.csv",
        file_path=str(test_file),
        file_type="csv",
    )

    return dataset


def test_preprocessing_recommendations_success(
    test_client,
    monkeypatch,
):
    client, user_id, user_directory = test_client

    dataset = create_dataset(
        user_id,
        user_directory,
    )

    monkeypatch.setattr(
        datasets_api,
        "get_user_dataset",
        lambda **kwargs: dataset,
    )

    response = client.post(
        f"/datasets/{dataset.id}/preprocessing/recommendations"
    )

    assert response.status_code == 200

    result = response.json()

    assert result["dataset_id"] == str(dataset.id)

    assert "age" in result["numerical_columns"]
    assert "salary" in result["numerical_columns"]

    assert "city" in result["categorical_columns"]

    assert (
        result["recommended_config"]["mode"]
        == "automatic"
    )

    assert (
        result["recommended_config"]["missing_values"]["age"]["strategy"]
        == "median"
    )

    assert result["warnings"] == []


def test_preprocessing_recommendations_with_target(
    test_client,
    monkeypatch,
):
    client, user_id, user_directory = test_client

    dataset = create_dataset(
        user_id,
        user_directory,
    )

    monkeypatch.setattr(
        datasets_api,
        "get_user_dataset",
        lambda **kwargs: dataset,
    )

    response = client.post(
        f"/datasets/{dataset.id}/preprocessing/recommendations",
        params={"target_column": "target"},
    )

    assert response.status_code == 200

    result = response.json()

    assert (
        result["recommended_config"]["target_column"]
        == "target"
    )

    assert "target" not in result["recommended_config"]["scaling"]

    assert any(
        "target column" in warning.lower()
        for warning in result["warnings"]
    )


def test_preprocessing_recommendations_dataset_not_found(
    test_client,
    monkeypatch,
):
    client, user_id, user_directory = test_client

    monkeypatch.setattr(
        datasets_api,
        "get_user_dataset",
        lambda **kwargs: None,
    )

    response = client.post(
        f"/datasets/{uuid.uuid4()}/preprocessing/recommendations"
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Dataset not found"


def test_preprocessing_recommendations_file_not_found(
    test_client,
    monkeypatch,
):
    client, user_id, user_directory = test_client

    dataset = SimpleNamespace(
        id=uuid.uuid4(),
        user_id=user_id,
        file_name="missing.csv",
        file_path=str(user_directory / "missing.csv"),
        file_type="csv",
    )

    monkeypatch.setattr(
        datasets_api,
        "get_user_dataset",
        lambda **kwargs: dataset,
    )

    response = client.post(
        f"/datasets/{dataset.id}/preprocessing/recommendations"
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Dataset file not found"


def test_preprocessing_recommendations_rejects_outside_user_directory(
    test_client,
    monkeypatch,
    tmp_path,
):
    client, user_id, user_directory = test_client

    outside_file = tmp_path / "outside.csv"
    outside_file.write_text(
        "age\n20\n30\n",
        encoding="utf-8",
    )

    dataset = SimpleNamespace(
        id=uuid.uuid4(),
        user_id=user_id,
        file_name="outside.csv",
        file_path=str(outside_file),
        file_type="csv",
    )

    monkeypatch.setattr(
        datasets_api,
        "get_user_dataset",
        lambda **kwargs: dataset,
    )

    response = client.post(
        f"/datasets/{dataset.id}/preprocessing/recommendations"
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Dataset file not found"


def test_preprocessing_recommendations_unsupported_file_type(
    test_client,
    monkeypatch,
):
    client, user_id, user_directory = test_client

    test_file = user_directory / "dataset.txt"
    test_file.write_text("sample", encoding="utf-8")

    dataset = SimpleNamespace(
        id=uuid.uuid4(),
        user_id=user_id,
        file_name="dataset.txt",
        file_path=str(test_file),
        file_type="txt",
    )

    monkeypatch.setattr(
        datasets_api,
        "get_user_dataset",
        lambda **kwargs: dataset,
    )

    response = client.post(
        f"/datasets/{dataset.id}/preprocessing/recommendations"
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Unsupported dataset file type"


def test_preprocessing_recommendations_invalid_target(
    test_client,
    monkeypatch,
):
    client, user_id, user_directory = test_client

    dataset = create_dataset(
        user_id,
        user_directory,
    )

    monkeypatch.setattr(
        datasets_api,
        "get_user_dataset",
        lambda **kwargs: dataset,
    )

    response = client.post(
        f"/datasets/{dataset.id}/preprocessing/recommendations",
        params={"target_column": "unknown"},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Target column not found in dataset"


def test_preprocess_dataset_success(
    test_client,
    monkeypatch,
):
    client, user_id, user_directory = test_client

    dataset = create_dataset(
        user_id,
        user_directory,
    )

    processed_dataframe = pd.DataFrame({
        "age": [20, 30, 40],
        "city": ["A", "B", "C"],
        "target": [0, 1, 0],
    })

    version = SimpleNamespace(
        id=uuid.uuid4(),
        dataset_id=dataset.id,
        version_number=1,
        file_size=150,
        row_count=3,
        column_count=3,
        schema_info={
            "file_name": "processed.csv",
            "file_type": "csv",
        },
        target_column="target",
    )

    monkeypatch.setattr(
        datasets_api,
        "get_user_dataset",
        lambda **kwargs: dataset,
    )

    monkeypatch.setattr(
        datasets_api,
        "preprocess_dataframe",
        lambda df, request: (
            processed_dataframe,
            {"rows_removed": 1},
        ),
    )

    captured = {}

    def mock_create_version(**kwargs):
        captured.update(kwargs)
        return version

    monkeypatch.setattr(
        datasets_api,
        "create_dataset_version",
        mock_create_version,
    )

    response = client.post(
        f"/datasets/{dataset.id}/preprocess",
        json={
            "mode": "manual",
            "target_column": "target",
            "remove_duplicates": True,
        },
    )

    assert response.status_code == 201

    result = response.json()

    assert result["id"] == str(version.id)
    assert result["dataset_id"] == str(dataset.id)
    assert result["version_number"] == 1
    assert result["row_count"] == 3
    assert result["column_count"] == 3
    assert result["target_column"] == "target"

    assert captured["user_id"] == user_id
    assert captured["dataset"] == dataset
    assert captured["dataframe"] is processed_dataframe
    assert captured["file_type"] == "csv"
    assert captured["target_column"] == "target"


def test_preprocess_dataset_not_found(
    test_client,
    monkeypatch,
):
    client, user_id, user_directory = test_client

    monkeypatch.setattr(
        datasets_api,
        "get_user_dataset",
        lambda **kwargs: None,
    )

    response = client.post(
        f"/datasets/{uuid.uuid4()}/preprocess",
        json={},
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Dataset not found"


def test_preprocess_dataset_invalid_configuration(
    test_client,
    monkeypatch,
):
    client, user_id, user_directory = test_client

    dataset = create_dataset(
        user_id,
        user_directory,
    )

    monkeypatch.setattr(
        datasets_api,
        "get_user_dataset",
        lambda **kwargs: dataset,
    )

    response = client.post(
        f"/datasets/{dataset.id}/preprocess",
        json={
            "target_column": "target",
            "scaling": {
                "target": "standard",
            },
        },
    )

    assert response.status_code == 422


def test_preprocess_dataset_processing_error(
    test_client,
    monkeypatch,
):
    client, user_id, user_directory = test_client

    dataset = create_dataset(
        user_id,
        user_directory,
    )

    monkeypatch.setattr(
        datasets_api,
        "get_user_dataset",
        lambda **kwargs: dataset,
    )

    def mock_preprocess(df, request):
        raise ValueError("Invalid preprocessing configuration")

    monkeypatch.setattr(
        datasets_api,
        "preprocess_dataframe",
        mock_preprocess,
    )

    response = client.post(
        f"/datasets/{dataset.id}/preprocess",
        json={
            "mode": "manual",
        },
    )

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "Invalid preprocessing configuration"
    )
