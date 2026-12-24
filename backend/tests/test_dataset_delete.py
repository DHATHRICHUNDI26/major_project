
import uuid

import pytest

from types import SimpleNamespace
from unittest.mock import MagicMock

from fastapi import HTTPException

from app.api import datasets as datasets_api
from app.services import file_service


@pytest.fixture
def deletion_setup(tmp_path, monkeypatch):
    user_id = uuid.uuid4()

    user_directory = tmp_path / str(user_id)
    user_directory.mkdir()

    monkeypatch.setattr(
        file_service,
        "STORAGE_ROOT",
        tmp_path,
    )

    current_user = SimpleNamespace(id=user_id)

    db = MagicMock()

    return db, current_user, user_id, user_directory


def test_delete_dataset_success(deletion_setup, monkeypatch):
    db, current_user, user_id, user_directory = deletion_setup

    # Create physical file.
    test_file = user_directory / "dataset.csv"
    test_file.write_text("id,name\n1,John\n")

    dataset = SimpleNamespace(
        id=uuid.uuid4(),
        user_id=user_id,
        file_path=str(test_file),
    )

    # Mock ownership lookup.
    monkeypatch.setattr(
        datasets_api,
        "get_user_dataset",
        lambda **kwargs: dataset,
    )

    # Execute deletion endpoint.
    response = datasets_api.remove_dataset(
        dataset_id=dataset.id,
        db=db,
        current_user=current_user,
    )

    # Verify database deletion.
    db.delete.assert_called_once_with(dataset)
    db.commit.assert_called_once()

    # Verify physical file deletion.
    assert not test_file.exists()

    # Verify endpoint response.
    assert response is None


def test_delete_dataset_database_commit_failure(
    deletion_setup,
    monkeypatch,
):
    db, current_user, user_id, user_directory = deletion_setup

    # Create physical file.
    test_file = user_directory / "dataset.csv"
    test_file.write_text("id,name\n1,John\n")

    dataset = SimpleNamespace(
        id=uuid.uuid4(),
        user_id=user_id,
        file_path=str(test_file),
    )

    # Mock ownership lookup.
    monkeypatch.setattr(
        datasets_api,
        "get_user_dataset",
        lambda **kwargs: dataset,
    )

    # Simulate database commit failure.
    db.commit.side_effect = Exception(
        "Database commit failed"
    )

    # Execute deletion and expect failure.
    with pytest.raises(Exception, match="Database commit failed"):
        datasets_api.remove_dataset(
            dataset_id=dataset.id,
            db=db,
            current_user=current_user,
        )

    # Verify rollback.
    db.rollback.assert_called_once()

    # Verify physical file remains.
    assert test_file.exists()


def test_delete_another_users_dataset(
    deletion_setup,
    monkeypatch,
):
    db, current_user, user_id, user_directory = deletion_setup

    another_user_id = uuid.uuid4()

    dataset = SimpleNamespace(
        id=uuid.uuid4(),
        user_id=another_user_id,
        file_path=str(user_directory / "secret.csv"),
    )

    # Simulate ownership-filtered lookup.
    monkeypatch.setattr(
        datasets_api,
        "get_user_dataset",
        lambda **kwargs: None,
    )

    with pytest.raises(HTTPException) as exc_info:
        datasets_api.remove_dataset(
            dataset_id=dataset.id,
            db=db,
            current_user=current_user,
        )

    assert exc_info.value.status_code == 404

    # Verify database and file deletion never occur.
    db.delete.assert_not_called()
    db.commit.assert_not_called()


def test_delete_dataset_without_file(
    deletion_setup,
    monkeypatch,
):
    db, current_user, user_id, user_directory = deletion_setup

    dataset = SimpleNamespace(
        id=uuid.uuid4(),
        user_id=user_id,
        file_path=None,
    )

    # Mock ownership lookup.
    monkeypatch.setattr(
        datasets_api,
        "get_user_dataset",
        lambda **kwargs: dataset,
    )

    # Execute deletion.
    response = datasets_api.remove_dataset(
        dataset_id=dataset.id,
        db=db,
        current_user=current_user,
    )

    # Verify database deletion.
    db.delete.assert_called_once_with(dataset)
    db.commit.assert_called_once()

    # Verify successful endpoint completion.
    assert response is None
