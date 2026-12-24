import uuid

import pytest
import asyncio
from types import SimpleNamespace
from unittest.mock import MagicMock
from openpyxl import Workbook
from fastapi import HTTPException, UploadFile
from io import BytesIO

from app.api import datasets as datasets_api
from app.services import file_service
from pathlib import Path
import pandas as pd

def test_delete_uploaded_file_success(tmp_path, monkeypatch):
    user_id = uuid.uuid4()

    user_directory = tmp_path / str(user_id)
    user_directory.mkdir()

    test_file = user_directory / "test.csv"
    test_file.write_text("id,name\n1,John\n")

    monkeypatch.setattr(
        file_service,
        "STORAGE_ROOT",
        tmp_path,
    )

    file_service.delete_uploaded_file(
        file_path=str(test_file),
        user_id=user_id,
    )

    assert not test_file.exists()


def test_delete_another_users_file_fails(tmp_path, monkeypatch):
    user_id = uuid.uuid4()
    another_user_id = uuid.uuid4()

    another_user_directory = tmp_path / str(another_user_id)
    another_user_directory.mkdir()

    test_file = another_user_directory / "test.csv"
    test_file.write_text("id,name\n1,John\n")

    monkeypatch.setattr(
        file_service,
        "STORAGE_ROOT",
        tmp_path,
    )

    with pytest.raises(ValueError):
        file_service.delete_uploaded_file(
            file_path=str(test_file),
            user_id=user_id,
        )

    assert test_file.exists()


def test_delete_file_outside_storage_fails(tmp_path, monkeypatch):
    user_id = uuid.uuid4()

    outside_directory = tmp_path / "outside"
    outside_directory.mkdir()

    test_file = outside_directory / "important.txt"
    test_file.write_text("Do not delete")

    monkeypatch.setattr(
        file_service,
        "STORAGE_ROOT",
        tmp_path / "uploads" / "datasets",
    )

    with pytest.raises(ValueError):
        file_service.delete_uploaded_file(
            file_path=str(test_file),
            user_id=user_id,
        )

    assert test_file.exists()



def test_upload_database_commit_failure_cleanup(tmp_path, monkeypatch):
    user_id = uuid.uuid4()
    dataset_id = uuid.uuid4()

    # Create user storage directory.
    user_directory = tmp_path / str(user_id)
    user_directory.mkdir()

    # Create the previous file.
    old_file = user_directory / "old.csv"
    old_file.write_text("id,name\n1,Old\n")

    # Create the newly uploaded file.
    new_file = user_directory / "new.csv"
    new_file.write_text("id,name\n2,New\n")

    # Configure storage root.
    monkeypatch.setattr(
        file_service,
        "STORAGE_ROOT",
        tmp_path,
    )

    # Mock dataset and user.
    dataset = SimpleNamespace(
        id=dataset_id,
        file_path=str(old_file),
        file_name="old.csv",
        file_size=17,
        file_type="csv",
        uploaded_at=None,
    )

    current_user = SimpleNamespace(id=user_id)

    # Mock database session.
    db = MagicMock()

    db.commit.side_effect = Exception("Database commit failed")

    # Mock dataset ownership lookup.
    monkeypatch.setattr(
        datasets_api,
        "get_user_dataset",
        lambda **kwargs: dataset,
    )

    # Mock successful file upload.
    async def mock_save_uploaded_file(**kwargs):
        return str(new_file), new_file.stat().st_size

    monkeypatch.setattr(
        datasets_api,
        "save_uploaded_file",
        mock_save_uploaded_file,
    )

    # Create an upload file.
    upload = UploadFile(
        filename="new.csv",
        file=BytesIO(b"id,name\n2,New\n"),
    )

    # Execute endpoint and verify HTTP 500.
    with pytest.raises(HTTPException) as exc_info:
        asyncio.run(
            datasets_api.upload_dataset_file(
                dataset_id=dataset_id,
                file=upload,
                db=db,
                current_user=current_user,
            )
        )

    # Verify HTTP response.
    assert exc_info.value.status_code == 500
    assert exc_info.value.detail == "Could not save file metadata"

    # Verify database rollback.
    db.rollback.assert_called_once()

    # Verify new file was deleted.
    assert not new_file.exists()

    # Verify previous file remains.
    assert old_file.exists()
        # Verify refresh is not called after commit failure.
    db.refresh.assert_not_called()

def test_upload_valid_csv_success(tmp_path, monkeypatch):
    user_id = uuid.uuid4()

    monkeypatch.setattr(
        file_service,
        "STORAGE_ROOT",
        tmp_path,
    )

    upload = UploadFile(
        filename="data.csv",
        file=BytesIO(b"id,name\n1,John\n2,Alex\n"),
    )

    file_path, file_size = asyncio.run(
        file_service.save_uploaded_file(
            file=upload,
            user_id=user_id,
        )
    )

    assert Path(file_path).exists()
    assert Path(file_path).suffix == ".csv"
    assert file_size > 0

    assert Path(file_path).read_bytes() == (
        b"id,name\n1,John\n2,Alex\n"
    )


def test_upload_valid_xlsx_success(tmp_path, monkeypatch):
    user_id = uuid.uuid4()

    monkeypatch.setattr(
        file_service,
        "STORAGE_ROOT",
        tmp_path,
    )

    # Create a valid Excel workbook in memory.
    workbook = Workbook()
    worksheet = workbook.active

    worksheet.append(["id", "name"])
    worksheet.append([1, "John"])
    worksheet.append([2, "Alex"])

    excel_buffer = BytesIO()
    workbook.save(excel_buffer)
    workbook.close()

    excel_buffer.seek(0)

    upload = UploadFile(
        filename="data.xlsx",
        file=excel_buffer,
    )

    file_path, file_size = asyncio.run(
        file_service.save_uploaded_file(
            file=upload,
            user_id=user_id,
        )
    )

    assert Path(file_path).exists()
    assert Path(file_path).suffix == ".xlsx"
    assert file_size > 0


def test_upload_invalid_csv_cleanup(tmp_path, monkeypatch):
    user_id = uuid.uuid4()

    monkeypatch.setattr(
        file_service,
        "STORAGE_ROOT",
        tmp_path,
    )

    # Invalid CSV with an unclosed quoted field.
    upload = UploadFile(
        filename="invalid.csv",
        file=BytesIO(b'id,name\n1,"John\n'),
    )

    with pytest.raises(
        ValueError,
        match="Invalid CSV file content",
    ):
        asyncio.run(
            file_service.save_uploaded_file(
                file=upload,
                user_id=user_id,
            )
        )

    user_directory = tmp_path / str(user_id)

    # Verify invalid upload was cleaned up.
    assert not list(user_directory.iterdir())


def test_upload_invalid_xlsx_cleanup(tmp_path, monkeypatch):
    user_id = uuid.uuid4()

    monkeypatch.setattr(
        file_service,
        "STORAGE_ROOT",
        tmp_path,
    )

    # Text content disguised as an Excel file.
    upload = UploadFile(
        filename="invalid.xlsx",
        file=BytesIO(b"This is not a valid Excel workbook"),
    )

    with pytest.raises(
        ValueError,
        match="Invalid XLSX file content",
    ):
        asyncio.run(
            file_service.save_uploaded_file(
                file=upload,
                user_id=user_id,
            )
        )

    user_directory = tmp_path / str(user_id)

    # Verify invalid upload was cleaned up.
    assert not list(user_directory.iterdir())




def test_save_processed_csv_success(tmp_path, monkeypatch):
    user_id = uuid.uuid4()

    monkeypatch.setattr(
        file_service,
        "STORAGE_ROOT",
        tmp_path,
    )

    dataframe = pd.DataFrame({
        "age": [20, 30],
        "city": ["Delhi", "Mumbai"],
    })

    file_path, file_size = file_service.save_processed_dataset(
        dataframe=dataframe,
        user_id=user_id,
        file_type="csv",
    )

    saved_file = Path(file_path)

    assert saved_file.exists()
    assert saved_file.parent == tmp_path / str(user_id)
    assert saved_file.suffix == ".csv"
    assert file_size == saved_file.stat().st_size
    assert file_size > 0

    saved_dataframe = pd.read_csv(saved_file)

    assert list(saved_dataframe.columns) == ["age", "city"]
    assert len(saved_dataframe) == 2


def test_save_processed_xlsx_success(tmp_path, monkeypatch):
    user_id = uuid.uuid4()

    monkeypatch.setattr(
        file_service,
        "STORAGE_ROOT",
        tmp_path,
    )

    dataframe = pd.DataFrame({
        "age": [20, 30],
        "city": ["Delhi", "Mumbai"],
    })

    file_path, file_size = file_service.save_processed_dataset(
        dataframe=dataframe,
        user_id=user_id,
        file_type="xlsx",
    )

    saved_file = Path(file_path)

    assert saved_file.exists()
    assert saved_file.suffix == ".xlsx"
    assert file_size == saved_file.stat().st_size

    saved_dataframe = pd.read_excel(saved_file)

    assert list(saved_dataframe.columns) == ["age", "city"]
    assert len(saved_dataframe) == 2


def test_save_processed_dataset_unsupported_type(
    tmp_path,
    monkeypatch,
):
    user_id = uuid.uuid4()

    monkeypatch.setattr(
        file_service,
        "STORAGE_ROOT",
        tmp_path,
    )

    dataframe = pd.DataFrame({"age": [20, 30]})

    with pytest.raises(ValueError, match="Only CSV and XLSX"):
        file_service.save_processed_dataset(
            dataframe=dataframe,
            user_id=user_id,
            file_type="json",
        )

    assert not (tmp_path / str(user_id)).exists()


def test_save_processed_dataset_rejects_empty_dataframe(
    tmp_path,
    monkeypatch,
):
    user_id = uuid.uuid4()

    monkeypatch.setattr(
        file_service,
        "STORAGE_ROOT",
        tmp_path,
    )

    dataframe = pd.DataFrame()

    with pytest.raises(ValueError, match="empty processed dataset"):
        file_service.save_processed_dataset(
            dataframe=dataframe,
            user_id=user_id,
            file_type="csv",
        )


def test_save_processed_dataset_cleans_up_on_failure(
    tmp_path,
    monkeypatch,
):
    user_id = uuid.uuid4()

    monkeypatch.setattr(
        file_service,
        "STORAGE_ROOT",
        tmp_path,
    )

    dataframe = pd.DataFrame({"age": [20, 30]})

    def fail_validation(**kwargs):
        raise ValueError("Validation failed")

    monkeypatch.setattr(
        file_service,
        "validate_uploaded_file",
        fail_validation,
    )

    with pytest.raises(ValueError, match="Validation failed"):
        file_service.save_processed_dataset(
            dataframe=dataframe,
            user_id=user_id,
            file_type="csv",
        )

    user_directory = tmp_path / str(user_id)

    assert list(user_directory.iterdir()) == []
