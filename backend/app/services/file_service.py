
import csv
import uuid

from pathlib import Path

from fastapi import UploadFile
from openpyxl import load_workbook

from app.core.config import settings


# Storage directory: backend/uploads/datasets
STORAGE_ROOT = (
    Path(__file__).resolve().parents[2]
    / "uploads"
    / "datasets"
)

# Supported file extensions.
ALLOWED_EXTENSIONS = {".csv", ".xlsx"}

# Upload configuration.
CHUNK_SIZE = 1024 * 1024  # 1 MB


def validate_uploaded_file(
    file_path: str,
    extension: str,
) -> None:
    """
    Validate the actual contents of CSV and XLSX files.
    """

    if extension == ".csv":

        try:
            with open(
                file_path,
                "r",
                encoding="utf-8-sig",
                newline="",
            ) as csv_file:

                reader = csv.reader(
                    csv_file,
                    strict=True,
                )

                first_row = next(reader, None)

                if first_row is None:
                    raise ValueError(
                        "CSV file is empty"
                    )

                # Parse the remaining rows to detect malformed CSV.
                for _ in reader:
                    pass

        except (UnicodeDecodeError, csv.Error) as exc:
            raise ValueError(
                "Invalid CSV file content"
            ) from exc

    elif extension == ".xlsx":

        workbook = None

        try:
            workbook = load_workbook(
                filename=file_path,
                read_only=True,
                data_only=True,
            )

            if not workbook.sheetnames:
                raise ValueError(
                    "Excel workbook contains no worksheets"
                )

            # Read every worksheet to validate its contents.
            for worksheet in workbook.worksheets:
                for _ in worksheet.iter_rows(
                    values_only=True
                ):
                    pass

        except Exception as exc:
            raise ValueError(
                "Invalid XLSX file content"
            ) from exc

        finally:
            if workbook is not None:
                workbook.close()


async def save_uploaded_file(
    file: UploadFile,
    user_id: uuid.UUID,
) -> tuple[str, int]:

    original_name = file.filename or ""
    extension = Path(original_name).suffix.lower()

    # 1. Validate file extension.
    if extension not in ALLOWED_EXTENSIONS:
        raise ValueError(
            "Only CSV and XLSX files are supported"
        )

    max_size = (
        settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    )

    # 2. Create a user-specific storage directory.
    user_directory = STORAGE_ROOT / str(user_id)

    user_directory.mkdir(
        parents=True,
        exist_ok=True,
    )

    # 3. Generate a unique server-side filename.
    stored_filename = f"{uuid.uuid4()}{extension}"

    file_path = user_directory / stored_filename

    total_size = 0

    try:
        # 4. Save file in 1 MB chunks.
        with file_path.open("wb") as destination:

            while True:
                chunk = await file.read(CHUNK_SIZE)

                if not chunk:
                    break

                total_size += len(chunk)

                # 5. Enforce maximum upload size.
                if total_size > max_size:
                    raise ValueError(
                        f"File exceeds the "
                        f"{settings.MAX_UPLOAD_SIZE_MB} MB limit"
                    )

                destination.write(chunk)

        # 6. Validate actual file contents.
        validate_uploaded_file(
            file_path=str(file_path),
            extension=extension,
        )

    except Exception:
        # 7. Remove incomplete or invalid uploads.
        if file_path.exists():
            file_path.unlink()

        raise

    finally:
        # 8. Always close uploaded file.
        await file.close()

    # 9. Return stored file path and size.
    return str(file_path), total_size


def delete_uploaded_file(
    file_path: str,
    user_id: uuid.UUID,
) -> None:
    """
    Safely delete a file belonging to a specific user.
    """

    if not file_path:
        return

    # 1. Resolve the user's storage directory.
    user_directory = (
        STORAGE_ROOT / str(user_id)
    ).resolve()

    # 2. Resolve the target file path.
    target_path = Path(file_path).resolve()

    # 3. Prevent cross-user and directory traversal deletion.
    try:
        target_path.relative_to(user_directory)

    except ValueError:
        raise ValueError(
            "Cannot delete files outside the user's dataset directory"
        )

    # 4. Delete the physical file if it exists.
    if target_path.is_file():
        target_path.unlink()


def save_processed_dataset(
    dataframe,
    user_id: uuid.UUID,
    file_type: str,
) -> tuple[str, int]:
    """
    Save a processed DataFrame as a separate user-owned dataset file.

    The original uploaded dataset is never modified.
    """

    normalized_type = file_type.lower().strip().lstrip(".")

    if normalized_type not in {"csv", "xlsx"}:
        raise ValueError(
            "Only CSV and XLSX files are supported"
        )

    if dataframe.empty or len(dataframe.columns) == 0:
        raise ValueError(
            "Cannot save an empty processed dataset"
        )

    user_directory = STORAGE_ROOT / str(user_id)

    user_directory.mkdir(
        parents=True,
        exist_ok=True,
    )

    stored_filename = f"{uuid.uuid4()}.{normalized_type}"
    file_path = user_directory / stored_filename

    try:
        if normalized_type == "csv":
            dataframe.to_csv(
                file_path,
                index=False,
                encoding="utf-8-sig",
            )

        else:
            dataframe.to_excel(
                file_path,
                index=False,
                engine="openpyxl",
            )

        # Validate the generated file.
        validate_uploaded_file(
            file_path=str(file_path),
            extension=f".{normalized_type}",
        )

        file_size = file_path.stat().st_size

        if file_size <= 0:
            raise ValueError(
                "Processed dataset file is empty"
            )

        return str(file_path), file_size

    except Exception:
        if file_path.exists():
            file_path.unlink()

        raise

