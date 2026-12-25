
import uuid

from pathlib import Path

from fastapi import UploadFile

from app.core.config import settings


# Separate storage directory for uploaded models.
# backend/uploads/models/<user_id>/
MODEL_STORAGE_ROOT = (
    Path(__file__).resolve().parents[2]
    / "uploads"
    / "models"
)

# Only these model formats are supported initially.
ALLOWED_MODEL_EXTENSIONS = {
    ".pkl",
    ".joblib",
}

# Upload configuration.
CHUNK_SIZE = 1024 * 1024  # 1 MB


async def save_uploaded_model(
    file: UploadFile,
    user_id: uuid.UUID,
) -> tuple[str, int]:
    """
    Save an uploaded model file in the user's model directory.

    Files are stored without deserialization or execution.
    Returns the stored file path and file size.
    """

    file_path = None

    try:
        original_name = file.filename or ""
        extension = Path(original_name).suffix.lower()

        # 1. Validate file extension.
        if extension not in ALLOWED_MODEL_EXTENSIONS:
            raise ValueError(
                "Only PKL and Joblib model files are supported"
            )

        max_size = (
            settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
        )

        # 2. Create a user-specific model directory.
        user_directory = (
            MODEL_STORAGE_ROOT / str(user_id)
        )

        user_directory.mkdir(
            parents=True,
            exist_ok=True,
        )

        # 3. Generate a unique server-side filename.
        stored_filename = (
            f"{uuid.uuid4()}{extension}"
        )

        file_path = user_directory / stored_filename

        total_size = 0

        # 4. Save the file in chunks.
        with file_path.open("wb") as destination:

            while True:
                chunk = await file.read(CHUNK_SIZE)

                if not chunk:
                    break

                total_size += len(chunk)

                # 5. Enforce the upload size limit.
                if total_size > max_size:
                    raise ValueError(
                        f"File exceeds the "
                        f"{settings.MAX_UPLOAD_SIZE_MB} MB limit"
                    )

                destination.write(chunk)

        # 6. Reject empty files.
        if total_size == 0:
            raise ValueError(
                "Uploaded model file is empty"
            )

        # Do not deserialize uploaded Pickle or Joblib files.

        return str(file_path), total_size

    except Exception:
        # 7. Remove incomplete uploads.
        if file_path is not None and file_path.exists():
            file_path.unlink()

        raise

    finally:
        # 8. Always close the uploaded file.
        await file.close()


def delete_uploaded_model(
    file_path: str,
    user_id: uuid.UUID,
) -> None:
    """
    Safely delete a model file belonging to a specific user.
    """

    if not file_path:
        return

    # 1. Resolve the user's model storage directory.
    user_directory = (
        MODEL_STORAGE_ROOT / str(user_id)
    ).resolve()

    # 2. Resolve the target file path.
    target_path = Path(file_path).resolve()

    # 3. Prevent cross-user and directory traversal deletion.
    try:
        target_path.relative_to(user_directory)

    except ValueError:
        raise ValueError(
            "Cannot delete files outside the user's model directory"
        )

    # 4. Delete the file if it exists.
    if target_path.is_file():
        target_path.unlink()
