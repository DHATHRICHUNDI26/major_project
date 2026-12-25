
import uuid

from io import BytesIO
from pathlib import Path

import pytest

from fastapi import UploadFile

from app.services import model_file_service


@pytest.fixture
def model_storage(tmp_path, monkeypatch):
    storage_root = tmp_path / "uploads" / "models"

    monkeypatch.setattr(
        model_file_service,
        "MODEL_STORAGE_ROOT",
        storage_root,
    )

    return storage_root


def create_upload_file(
    filename: str,
    content: bytes,
) -> UploadFile:
    return UploadFile(
        filename=filename,
        file=BytesIO(content),
    )


@pytest.mark.anyio
async def test_save_pkl_model(
    model_storage,
):
    user_id = uuid.uuid4()

    file = create_upload_file(
        "model.pkl",
        b"sample model content",
    )

    file_path, file_size = (
        await model_file_service.save_uploaded_model(
            file,
            user_id,
        )
    )

    saved_path = Path(file_path)

    assert saved_path.exists()
    assert saved_path.suffix == ".pkl"
    assert saved_path.parent == model_storage / str(user_id)
    assert saved_path.read_bytes() == b"sample model content"
    assert file_size == len(b"sample model content")


@pytest.mark.anyio
async def test_save_joblib_model(
    model_storage,
):
    user_id = uuid.uuid4()

    file = create_upload_file(
        "model.joblib",
        b"sample joblib content",
    )

    file_path, file_size = (
        await model_file_service.save_uploaded_model(
            file,
            user_id,
        )
    )

    saved_path = Path(file_path)

    assert saved_path.exists()
    assert saved_path.suffix == ".joblib"
    assert file_size == len(b"sample joblib content")


@pytest.mark.anyio
async def test_save_model_generates_unique_filename(
    model_storage,
):
    user_id = uuid.uuid4()

    first_file = create_upload_file(
        "model.pkl",
        b"first model",
    )

    second_file = create_upload_file(
        "model.pkl",
        b"second model",
    )

    first_path, _ = (
        await model_file_service.save_uploaded_model(
            first_file,
            user_id,
        )
    )

    second_path, _ = (
        await model_file_service.save_uploaded_model(
            second_file,
            user_id,
        )
    )

    assert first_path != second_path


@pytest.mark.anyio
async def test_reject_unsupported_extension(
    model_storage,
):
    user_id = uuid.uuid4()

    file = create_upload_file(
        "model.onnx",
        b"sample model",
    )

    with pytest.raises(
        ValueError,
        match="Only PKL and Joblib",
    ):
        await model_file_service.save_uploaded_model(
            file,
            user_id,
        )


@pytest.mark.anyio
async def test_reject_empty_model_file(
    model_storage,
):
    user_id = uuid.uuid4()

    file = create_upload_file(
        "model.pkl",
        b"",
    )

    with pytest.raises(
        ValueError,
        match="empty",
    ):
        await model_file_service.save_uploaded_model(
            file,
            user_id,
        )

    user_directory = model_storage / str(user_id)

    assert list(user_directory.iterdir()) == []


@pytest.mark.anyio
async def test_reject_model_exceeding_size_limit(
    model_storage,
    monkeypatch,
):
    user_id = uuid.uuid4()

    monkeypatch.setattr(
        model_file_service.settings,
        "MAX_UPLOAD_SIZE_MB",
        1,
    )

    file = create_upload_file(
        "large_model.pkl",
        b"x" * (1024 * 1024 + 1),
    )

    with pytest.raises(
        ValueError,
        match="File exceeds",
    ):
        await model_file_service.save_uploaded_model(
            file,
            user_id,
        )

    user_directory = model_storage / str(user_id)

    assert list(user_directory.iterdir()) == []


@pytest.mark.anyio
async def test_model_uploads_are_user_isolated(
    model_storage,
):
    first_user = uuid.uuid4()
    second_user = uuid.uuid4()

    first_file = create_upload_file(
        "model.pkl",
        b"first user model",
    )

    second_file = create_upload_file(
        "model.pkl",
        b"second user model",
    )

    first_path, _ = (
        await model_file_service.save_uploaded_model(
            first_file,
            first_user,
        )
    )

    second_path, _ = (
        await model_file_service.save_uploaded_model(
            second_file,
            second_user,
        )
    )

    assert Path(first_path).parent == (
        model_storage / str(first_user)
    )

    assert Path(second_path).parent == (
        model_storage / str(second_user)
    )


def test_delete_uploaded_model(
    model_storage,
):
    user_id = uuid.uuid4()

    user_directory = model_storage / str(user_id)
    user_directory.mkdir(parents=True)

    model_path = user_directory / "model.pkl"
    model_path.write_bytes(b"sample model")

    model_file_service.delete_uploaded_model(
        str(model_path),
        user_id,
    )

    assert not model_path.exists()


def test_delete_model_outside_user_directory_is_rejected(
    model_storage,
):
    first_user = uuid.uuid4()
    second_user = uuid.uuid4()

    second_user_directory = (
        model_storage / str(second_user)
    )

    second_user_directory.mkdir(parents=True)

    model_path = second_user_directory / "model.pkl"
    model_path.write_bytes(b"another user's model")

    with pytest.raises(
        ValueError,
        match="outside the user's model directory",
    ):
        model_file_service.delete_uploaded_model(
            str(model_path),
            first_user,
        )

    assert model_path.exists()


def test_delete_missing_model_file(
    model_storage,
):
    user_id = uuid.uuid4()

    user_directory = model_storage / str(user_id)
    user_directory.mkdir(parents=True)

    model_path = user_directory / "missing.pkl"

    model_file_service.delete_uploaded_model(
        str(model_path),
        user_id,
    )

    assert not model_path.exists()
