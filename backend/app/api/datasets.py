
from uuid import UUID

from datetime import datetime, timezone
from pathlib import Path
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    UploadFile,
    File,
    status,
)
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.schemas.dataset import (
    DatasetCreate,
    DatasetUpdate,
    DatasetResponse,
)
from app.services.dataset_service import (
    create_dataset,
    get_user_datasets,
    get_user_dataset,
    update_dataset,
    delete_dataset,
)
from app.services import file_service

from app.services.file_service import (
    save_uploaded_file,
    delete_uploaded_file,
)
from fastapi import Query

from app.schemas.dataset_preview import DatasetPreviewResponse

from app.services.dataset_preview_service import (
    preview_csv,
    preview_xlsx,
)
from app.schemas.dataset_profiling import DatasetProfilingResponse
from app.services.dataset_profiling_service import (
    profile_csv,
    profile_xlsx,
)
from app.schemas.dataset_insights import DatasetInsightsResponse

from app.services.dataset_insights_service import get_dataset_insights
from app.schemas.dataset_visualization import (
    DatasetVisualizationResponse,
)

from app.services.dataset_visualization_service import (
    get_dataset_visualizations,
)

router = APIRouter(
    prefix="/datasets",
    tags=["Datasets"],
)


@router.post(
    "/",
    response_model=DatasetResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_new_dataset(
    dataset_data: DatasetCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return create_dataset(
        db=db,
        user_id=current_user.id,
        dataset_data=dataset_data,
    )


@router.get(
    "/",
    response_model=list[DatasetResponse],
)
def list_datasets(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return get_user_datasets(
        db=db,
        user_id=current_user.id,
    )


@router.get(
    "/{dataset_id}",
    response_model=DatasetResponse,
)
def retrieve_dataset(
    dataset_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    dataset = get_user_dataset(
        db=db,
        dataset_id=dataset_id,
        user_id=current_user.id,
    )

    if dataset is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Dataset not found",
        )

    return dataset


@router.put(
    "/{dataset_id}",
    response_model=DatasetResponse,
)
def modify_dataset(
    dataset_id: UUID,
    dataset_data: DatasetUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    dataset = get_user_dataset(
        db=db,
        dataset_id=dataset_id,
        user_id=current_user.id,
    )

    if dataset is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Dataset not found",
        )

    return update_dataset(
        db=db,
        dataset=dataset,
        dataset_data=dataset_data,
    )


@router.delete(
    "/{dataset_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def remove_dataset(
    dataset_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # 1. Verify dataset ownership.
    dataset = get_user_dataset(
        db=db,
        dataset_id=dataset_id,
        user_id=current_user.id,
    )

    if dataset is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Dataset not found",
        )

    # 2. Preserve the physical file path.
    old_file_path = dataset.file_path

    # 3. Delete the database record.
    # If the commit fails, the service rolls back
    # and the physical file remains untouched.
    delete_dataset(
        db=db,
        dataset=dataset,
    )

    # 4. Delete the physical file only after
    # successful database deletion.
    if old_file_path:
        try:
            delete_uploaded_file(
                file_path=old_file_path,
                user_id=current_user.id,
            )
        except (OSError, ValueError):
            # Database deletion has already succeeded.
            # Physical cleanup can be handled separately.
            pass

@router.get("/{dataset_id}/download")
def download_dataset_file(
    dataset_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # 1. Verify dataset ownership.
    dataset = get_user_dataset(
        db=db,
        dataset_id=dataset_id,
        user_id=current_user.id,
    )

    if dataset is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Dataset not found",
        )

    # 2. Check whether a file is associated with the dataset.
    if not dataset.file_path or not dataset.file_name:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Dataset file not found",
        )

    # 3. Resolve the user's storage directory.
    user_directory = (
        file_service.STORAGE_ROOT / str(current_user.id)
    ).resolve()

    # 4. Resolve the stored file path.
    target_path = Path(dataset.file_path).resolve()

    # 5. Prevent directory traversal and cross-user access.
    try:
        target_path.relative_to(user_directory)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Dataset file not found",
        )

    # 6. Verify the physical file exists.
    if not target_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Dataset file not found",
        )

    # 7. Return the file as a download.
    return FileResponse(
        path=target_path,
        filename=dataset.file_name,
        media_type="application/octet-stream",
    )
@router.get(
    "/{dataset_id}/preview",
    response_model=DatasetPreviewResponse,
)
def preview_dataset(
    dataset_id: UUID,
    limit: int = Query(default=10, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # 1. Verify dataset ownership.
    dataset = get_user_dataset(
        db=db,
        dataset_id=dataset_id,
        user_id=current_user.id,
    )

    if dataset is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Dataset not found",
        )

    # 2. Check file metadata.
    if not dataset.file_path or not dataset.file_name:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Dataset file not found",
        )

    # 3. Resolve the user's storage directory.
    user_directory = (
        file_service.STORAGE_ROOT / str(current_user.id)
    ).resolve()

    target_path = Path(dataset.file_path).resolve()

    # 4. Prevent directory traversal and cross-user access.
    try:
        target_path.relative_to(user_directory)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Dataset file not found",
        )

    # 5. Check physical file existence.
    if not target_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Dataset file not found",
        )

    # 6. Generate preview based on file type.
    try:
        if dataset.file_type == "csv":
            result = preview_csv(
                file_path=str(target_path),
                limit=limit,
            )

        elif dataset.file_type == "xlsx":
            result = preview_xlsx(
                file_path=str(target_path),
                limit=limit,
            )

        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Unsupported dataset file type",
            )

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )

    except Exception:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to generate dataset preview",
        )

    # 7. Return the complete preview response.
    return {
        "dataset_id": dataset.id,
        "file_name": dataset.file_name,
        "file_type": dataset.file_type,
        **result,
    }
@router.get(
    "/{dataset_id}/profile",
    response_model=DatasetProfilingResponse,
)
def profile_dataset(
    dataset_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # 1. Verify dataset ownership.
    dataset = get_user_dataset(
        db=db,
        dataset_id=dataset_id,
        user_id=current_user.id,
    )

    if dataset is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Dataset not found",
        )

    # 2. Check file metadata.
    if not dataset.file_path or not dataset.file_name:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Dataset file not found",
        )

    # 3. Resolve the user's storage directory.
    user_directory = (
        file_service.STORAGE_ROOT / str(current_user.id)
    ).resolve()

    target_path = Path(dataset.file_path).resolve()

    # 4. Prevent directory traversal and cross-user access.
    try:
        target_path.relative_to(user_directory)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Dataset file not found",
        )

    # 5. Check physical file existence.
    if not target_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Dataset file not found",
        )

    # 6. Validate file type.
    if dataset.file_type not in ("csv", "xlsx"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported dataset file type",
        )

    # 7. Generate dataset profile.
    try:
        if dataset.file_type == "csv":
            result = profile_csv(
                file_path=str(target_path),
            )
        else:
            result = profile_xlsx(
                file_path=str(target_path),
            )

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )

    except Exception:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to generate dataset profile",
        )

    # 8. Return the complete profiling response.
    return {
        "dataset_id": dataset.id,
        "file_name": dataset.file_name,
        "file_type": dataset.file_type,
        **result,
    }
@router.post(
    "/{dataset_id}/upload",
    response_model=DatasetResponse,
)
async def upload_dataset_file(
    dataset_id: UUID,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # 1. Verify dataset ownership.
    dataset = get_user_dataset(
        db=db,
        dataset_id=dataset_id,
        user_id=current_user.id,
    )

    if dataset is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Dataset not found",
        )

    # 2. Save the new file.
    try:
        file_path, file_size = await save_uploaded_file(
            file=file,
            user_id=current_user.id,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )

    except Exception:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="File upload failed",
        )

    # 3. Preserve the previous file path.
    old_file_path = dataset.file_path

    try:
        # 4. Update dataset metadata.
        dataset.file_name = file.filename
        dataset.file_path = file_path
        dataset.file_size = file_size
        dataset.file_type = Path(file_path).suffix.lower().lstrip(".")
        dataset.uploaded_at = datetime.now(timezone.utc)

        # 5. Commit database changes.
        
        db.commit()

    except Exception:
        db.rollback()

        # Remove the new file if database commit fails.
        try:
            delete_uploaded_file(
                file_path=file_path,
                user_id=current_user.id,
            )
        except (OSError, ValueError):
            pass

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not save file metadata",
        )

    # Refresh only after a successful commit.
    db.refresh(dataset)

    # 6. Delete the previous file only after successful commit.
    if old_file_path and old_file_path != file_path:
        try:
            delete_uploaded_file(
                file_path=old_file_path,
                user_id=current_user.id,
            )
        except (OSError, ValueError):
            # Keep the successful replacement intact.
            # An undeleted old file can be cleaned up separately.
            pass

    return dataset

@router.get(
    "/{dataset_id}/insights",
    response_model=DatasetInsightsResponse,
)
def get_dataset_insights_endpoint(
    dataset_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Generate statistical and structural insights for a dataset."""

    dataset = get_user_dataset(
        db=db,
        dataset_id=dataset_id,
        user_id=current_user.id,
    )

    if dataset is None:
        raise HTTPException(
            status_code=404,
            detail="Dataset not found",
        )

    if (
        not dataset.file_name
        or not dataset.file_path
        or not dataset.file_type
    ):
        raise HTTPException(
            status_code=404,
            detail="Dataset file not found",
        )

    user_directory = (
        file_service.STORAGE_ROOT / str(current_user.id)
    ).resolve()

    target_path = Path(dataset.file_path).resolve()

    try:
        target_path.relative_to(user_directory)

    except ValueError:
        raise HTTPException(
            status_code=404,
            detail="Dataset file not found",
        )

    if not target_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Dataset file not found",
        )

    if dataset.file_type not in ("csv", "xlsx"):
        raise HTTPException(
            status_code=400,
            detail="Unsupported dataset file type",
        )

    try:
        insights = get_dataset_insights(
            file_path=str(target_path),
            file_type=dataset.file_type,
        )

        return {
            "dataset_id": dataset.id,
            "file_name": dataset.file_name,
            "file_type": dataset.file_type,
            **insights,
        }

    except FileNotFoundError:
        raise HTTPException(
            status_code=404,
            detail="Dataset file not found",
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        )

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Unable to generate dataset insights",
        )

@router.get(
    "/{dataset_id}/visualizations",
    response_model=DatasetVisualizationResponse,
)
def get_dataset_visualizations_endpoint(
    dataset_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Generate chart-ready visualization data for a dataset."""

    dataset = get_user_dataset(
        db=db,
        dataset_id=dataset_id,
        user_id=current_user.id,
    )

    if dataset is None:
        raise HTTPException(
            status_code=404,
            detail="Dataset not found",
        )

    if (
        not dataset.file_name
        or not dataset.file_path
        or not dataset.file_type
    ):
        raise HTTPException(
            status_code=404,
            detail="Dataset file not found",
        )

    user_directory = (
        file_service.STORAGE_ROOT / str(current_user.id)
    ).resolve()

    target_path = Path(dataset.file_path).resolve()

    try:
        target_path.relative_to(user_directory)

    except ValueError:
        raise HTTPException(
            status_code=404,
            detail="Dataset file not found",
        )

    if not target_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Dataset file not found",
        )

    if dataset.file_type not in ("csv", "xlsx"):
        raise HTTPException(
            status_code=400,
            detail="Unsupported dataset file type",
        )

    try:
        visualizations = get_dataset_visualizations(
            file_path=str(target_path),
            file_type=dataset.file_type,
        )

        return {
            "dataset_id": dataset.id,
            "file_name": dataset.file_name,
            "file_type": dataset.file_type,
            **visualizations,
        }

    except FileNotFoundError:
        raise HTTPException(
            status_code=404,
            detail="Dataset file not found",
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        )

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Unable to generate dataset visualizations",
        )
