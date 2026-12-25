
import uuid
from types import SimpleNamespace
from unittest.mock import MagicMock

import pandas as pd
import pytest

from app.models.dataset import Dataset
from app.models.dataset_version import DatasetVersion
from app.services import dataset_version_service


class MockQuery:
    def __init__(self, result):
        self.result = result

    def filter(self, *args):
        return self

    def with_for_update(self):
        return self

    def order_by(self, *args):
        return self

    def first(self):
        return self.result


@pytest.fixture
def version_setup(monkeypatch, tmp_path):
    user_id = uuid.uuid4()
    dataset_id = uuid.uuid4()

    dataset = SimpleNamespace(
        id=dataset_id,
        user_id=user_id,
    )

    dataframe = pd.DataFrame({
        "age": [25, 30, 35],
        "city": ["A", "B", "C"],
    })

    saved_file = tmp_path / "processed.csv"

    db = MagicMock()

    query_results = {
        Dataset: dataset,
        DatasetVersion: None,
    }

    def mock_query(model):
        return MockQuery(query_results[model])

    db.query.side_effect = mock_query

    monkeypatch.setattr(
        dataset_version_service.file_service,
        "save_processed_dataset",
        lambda **kwargs: (str(saved_file), 120),
    )

    monkeypatch.setattr(
        dataset_version_service.file_service,
        "delete_uploaded_file",
        MagicMock(),
    )

    return {
        "user_id": user_id,
        "dataset": dataset,
        "dataframe": dataframe,
        "db": db,
        "query_results": query_results,
        "saved_file": saved_file,
    }


def test_create_first_dataset_version(version_setup):
    setup = version_setup

    version = dataset_version_service.create_dataset_version(
        db=setup["db"],
        dataset=setup["dataset"],
        user_id=setup["user_id"],
        dataframe=setup["dataframe"],
        file_type="csv",
        target_column="age",
        preprocessing_metadata={"removed_rows": 0},
        preprocessing_config={"remove_duplicates": True},
    )

    assert isinstance(version, DatasetVersion)
    assert version.version_number == 1
    assert version.dataset_id == setup["dataset"].id
    assert version.uploaded_by == setup["user_id"]
    assert version.row_count == 3
    assert version.column_count == 2
    assert version.file_size == 120
    assert version.target_column == "age"

    assert (
        version.schema_info["preprocessing_config"]
        == {"remove_duplicates": True}
    )

    assert setup["db"].add.call_count == 1
    setup["db"].commit.assert_called_once()
    setup["db"].refresh.assert_called_once_with(version)


def test_create_next_dataset_version(version_setup):
    setup = version_setup

    setup["query_results"][DatasetVersion] = SimpleNamespace(
        version_number=3,
    )

    version = dataset_version_service.create_dataset_version(
        db=setup["db"],
        dataset=setup["dataset"],
        user_id=setup["user_id"],
        dataframe=setup["dataframe"],
        file_type="csv",
        target_column=None,
        preprocessing_metadata={},
        preprocessing_config={},
    )

    assert version.version_number == 4


def test_reject_dataset_not_owned_by_user(version_setup):
    setup = version_setup

    setup["query_results"][Dataset] = None

    with pytest.raises(ValueError, match="Dataset not found"):
        dataset_version_service.create_dataset_version(
            db=setup["db"],
            dataset=setup["dataset"],
            user_id=setup["user_id"],
            dataframe=setup["dataframe"],
            file_type="csv",
            target_column=None,
            preprocessing_metadata={},
            preprocessing_config={},
        )

    setup["db"].add.assert_not_called()
    setup["db"].commit.assert_not_called()


def test_cleanup_file_when_database_commit_fails(
    version_setup,
    monkeypatch,
):
    setup = version_setup

    setup["db"].commit.side_effect = RuntimeError(
        "Database commit failed"
    )

    delete_mock = MagicMock()

    monkeypatch.setattr(
        dataset_version_service.file_service,
        "delete_uploaded_file",
        delete_mock,
    )

    with pytest.raises(
        RuntimeError,
        match="Database commit failed",
    ):
        dataset_version_service.create_dataset_version(
            db=setup["db"],
            dataset=setup["dataset"],
            user_id=setup["user_id"],
            dataframe=setup["dataframe"],
            file_type="csv",
            target_column=None,
            preprocessing_metadata={},
            preprocessing_config={},
        )

    setup["db"].rollback.assert_called_once()

    delete_mock.assert_called_once_with(
        file_path=str(setup["saved_file"]),
        user_id=setup["user_id"],
    )
