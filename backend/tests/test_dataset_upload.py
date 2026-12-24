
import asyncio
import uuid
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException, UploadFile

from app.api import datasets as datasets_api


@pytest.fixture
def upload_setup(tmp_path, monkeypatch):
    user_id = uuid.uuid4()
    dataset_id = uuid.uuid4()

    old_file = tmp_path / "old.csv"
    old_file.write_text("id,name\n1,Old\n")

    new_file = tmp_path / "new.csv"
    new_file.write_text("id,name\n2,New\n")

    dataset = SimpleNamespace(
        id=dataset_id,
        file_path=str(old_file),
        file_name="old.csv",
        file_size=17,
        file_type="csv",
        uploaded_at=None,
    )

    current_user = SimpleNamespace(id=user_id)
    db = MagicMock()

    monkeypatch.setattr(
        datasets_api,
        "get_user_dataset",
        lambda **kwargs: dataset,
    )

    return {
        "user_id": user_id,
        "dataset_id": dataset_id,
        "dataset": dataset,
        "current_user": current_user,
        "db": db,
        "old_file": old_file,
        "new_file": new_file,
    }


def test_upload_dataset_success(upload_setup, monkeypatch):
    data = upload_setup

    async def mock_save_uploaded_file(**kwargs):
        return str(data["new_file"]), data["new_file"].stat().st_size

    deleted_files = []

    def mock_delete_uploaded_file(**kwargs):
        deleted_files.append(kwargs["file_path"])

    monkeypatch.setattr(
        datasets_api,
        "save_uploaded_file",
        mock_save_uploaded_file,
    )

    monkeypatch.setattr(
        datasets_api,
        "delete_uploaded_file",
        mock_delete_uploaded_file,
    )

    upload = UploadFile(
        filename="new.csv",
        file=BytesIO(b"id,name\n2,New\n"),
    )

    result = asyncio.run(
        datasets_api.upload_dataset_file(
            dataset_id=data["dataset_id"],
            file=upload,
            db=data["db"],
            current_user=data["current_user"],
        )
    )

    assert result is data["dataset"]
    assert result.file_name == "new.csv"
    assert result.file_path == str(data["new_file"])
    assert result.file_type == "csv"
    assert result.file_size == data["new_file"].stat().st_size
    assert result.uploaded_at is not None

    data["db"].commit.assert_called_once()
    data["db"].refresh.assert_called_once_with(data["dataset"])

    assert deleted_files == [str(data["old_file"])]


def test_upload_dataset_invalid_file_returns_400(
    upload_setup,
    monkeypatch,
):
    data = upload_setup

    async def mock_save_uploaded_file(**kwargs):
        raise ValueError("Invalid CSV file content")

    monkeypatch.setattr(
        datasets_api,
        "save_uploaded_file",
        mock_save_uploaded_file,
    )

    upload = UploadFile(
        filename="invalid.csv",
        file=BytesIO(b"invalid content"),
    )

    with pytest.raises(HTTPException) as exc_info:
        asyncio.run(
            datasets_api.upload_dataset_file(
                dataset_id=data["dataset_id"],
                file=upload,
                db=data["db"],
                current_user=data["current_user"],
            )
        )

    assert exc_info.value.status_code == 400
    assert exc_info.value.detail == "Invalid CSV file content"

    data["db"].commit.assert_not_called()


def test_upload_dataset_unexpected_error_returns_500(
    upload_setup,
    monkeypatch,
):
    data = upload_setup

    async def mock_save_uploaded_file(**kwargs):
        raise RuntimeError("Unexpected upload error")

    monkeypatch.setattr(
        datasets_api,
        "save_uploaded_file",
        mock_save_uploaded_file,
    )

    upload = UploadFile(
        filename="data.csv",
        file=BytesIO(b"id,name\n1,John\n"),
    )

    with pytest.raises(HTTPException) as exc_info:
        asyncio.run(
            datasets_api.upload_dataset_file(
                dataset_id=data["dataset_id"],
                file=upload,
                db=data["db"],
                current_user=data["current_user"],
            )
        )

    assert exc_info.value.status_code == 500
    assert exc_info.value.detail == "File upload failed"

    data["db"].commit.assert_not_called()


def test_upload_dataset_not_found_returns_404(
    upload_setup,
    monkeypatch,
):
    data = upload_setup

    monkeypatch.setattr(
        datasets_api,
        "get_user_dataset",
        lambda **kwargs: None,
    )

    async def mock_save_uploaded_file(**kwargs):
        raise AssertionError("File upload should not be attempted")

    monkeypatch.setattr(
        datasets_api,
        "save_uploaded_file",
        mock_save_uploaded_file,
    )

    upload = UploadFile(
        filename="data.csv",
        file=BytesIO(b"id,name\n1,John\n"),
    )

    with pytest.raises(HTTPException) as exc_info:
        asyncio.run(
            datasets_api.upload_dataset_file(
                dataset_id=data["dataset_id"],
                file=upload,
                db=data["db"],
                current_user=data["current_user"],
            )
        )

    assert exc_info.value.status_code == 404
    assert exc_info.value.detail == "Dataset not found"

    data["db"].commit.assert_not_called()
