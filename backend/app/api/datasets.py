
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
from app.models.dataset_version import DatasetVersion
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
from app.schemas.dataset_preprocessing import (
    PreprocessingRequest,
    PreprocessingRecommendationResponse,
    DatasetVersionResponse,
)
from app.services.dataset_data_service import (
    load_dataset_dataframe,
)

from app.services.dataset_preprocessing_service import (
    detect_column_types,
    generate_preprocessing_recommendations,
    preprocess_dataframe,
)

from app.services.dataset_version_service import (
    create_dataset_version,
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

    # 2. Preserve the original dataset file path.
    old_file_path = dataset.file_path

    # 3. Collect all processed version file paths
    # before the database cascade deletes their records.
    versions = (
        db.query(DatasetVersion)
        .filter(
            DatasetVersion.dataset_id == dataset.id,
            DatasetVersion.uploaded_by == current_user.id,
        )
        .all()
    )

    version_file_paths = [
        version.file_path
        for version in versions
        if version.file_path
    ]

    # 4. Delete the dataset and its version records.
    # If the database operation fails, no physical files
    # will be deleted.
    delete_dataset(
        db=db,
        dataset=dataset,
    )

    # 5. Collect all physical files for cleanup.
    files_to_delete = []

    if old_file_path:
        files_to_delete.append(old_file_path)

    files_to_delete.extend(version_file_paths)

    # 6. Delete physical files only after successful
    # database deletion.
    for file_path in files_to_delete:
        try:
            delete_uploaded_file(
                file_path=file_path,
                user_id=current_user.id,
            )
        except (OSError, ValueError):
            # Database deletion has already succeeded.
            # Failed physical cleanup can be handled separately.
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

@router.post(
    "/{dataset_id}/preprocessing/recommendations",
    response_model=PreprocessingRecommendationResponse,
)
def get_preprocessing_recommendations(
    dataset_id: UUID,
    target_column: str | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Generate preprocessing recommendations for a dataset."""

    # 1. Verify dataset ownership.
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

    # 2. Validate dataset file metadata.
    if (
        not dataset.file_path
        or not dataset.file_name
        or not dataset.file_type
    ):
        raise HTTPException(
            status_code=404,
            detail="Dataset file not found",
        )

    # 3. Validate the user's storage directory.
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

    # 4. Load the dataset and generate recommendations.
       # 4. Load the dataset and generate recommendations.
    try:
        dataframe = load_dataset_dataframe(
            file_path=str(target_path),
            file_type=dataset.file_type,
        )

        recommendation_result = generate_preprocessing_recommendations(
            df=dataframe,
            target_column=target_column,
        )

        return PreprocessingRecommendationResponse(
            dataset_id=dataset.id,
            numerical_columns=recommendation_result["numerical_columns"],
            categorical_columns=recommendation_result["categorical_columns"],
            recommended_config=recommendation_result["recommended_config"],
            warnings=recommendation_result["warnings"],
        )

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
            detail="Unable to generate preprocessing recommendations",
        )

@router.post(
    "/{dataset_id}/preprocess",
    response_model=DatasetVersionResponse,
    status_code=status.HTTP_201_CREATED,
)
def preprocess_dataset_endpoint(
    dataset_id: UUID,
    request: PreprocessingRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Preprocess a dataset and create a new dataset version."""

    # 1. Verify dataset ownership.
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

    # 2. Validate dataset file metadata.
    if (
        not dataset.file_path
        or not dataset.file_name
        or not dataset.file_type
    ):
        raise HTTPException(
            status_code=404,
            detail="Dataset file not found",
        )

    # 3. Validate the user's storage directory.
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
        # 4. Load the original dataset.
        dataframe = load_dataset_dataframe(
            file_path=str(target_path),
            file_type=dataset.file_type,
        )

        # 5. Apply preprocessing.
        processed_dataframe, metadata = preprocess_dataframe(
            df=dataframe,
            request=request,
        )

        # 6. Create a new dataset version.
        version = create_dataset_version(
            db=db,
            dataset=dataset,
            user_id=current_user.id,
            dataframe=processed_dataframe,
            file_type=dataset.file_type,
            target_column=request.target_column,
            preprocessing_metadata=metadata,
            preprocessing_config=request.model_dump(mode="json"),
        )

        return version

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
            detail="Unable to preprocess dataset",
        )
@router.get(
    "/{dataset_id}/versions",
    response_model=list[DatasetVersionResponse],
)
def list_dataset_versions(
    dataset_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List all versions belonging to the authenticated user's dataset."""

    # 1. Verify dataset ownership.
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

    # 2. Retrieve versions belonging to this dataset and user.
    versions = (
        db.query(DatasetVersion)
        .filter(
            DatasetVersion.dataset_id == dataset.id,
            DatasetVersion.uploaded_by == current_user.id,
        )
        .order_by(
            DatasetVersion.version_number.desc()
        )
        .all()
    )

    return versions

@router.get(
    "/{dataset_id}/versions/{version_id}",
    response_model=DatasetVersionResponse,
)
def get_dataset_version(
    dataset_id: UUID,
    version_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Retrieve a specific version of the authenticated user's dataset."""

    # 1. Verify dataset ownership.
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

    # 2. Retrieve the requested version with ownership checks.
    version = (
        db.query(DatasetVersion)
        .filter(
            DatasetVersion.id == version_id,
            DatasetVersion.dataset_id == dataset.id,
            DatasetVersion.uploaded_by == current_user.id,
        )
        .first()
    )

    if version is None:
        raise HTTPException(
            status_code=404,
            detail="Dataset version not found",
        )

    return version

@router.get(
    "/{dataset_id}/versions/{version_id}/download",
)
def download_dataset_version(
    dataset_id: UUID,
    version_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Download a specific version of the authenticated user's dataset."""

    # 1. Verify dataset ownership.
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

    # 2. Retrieve the requested version with ownership checks.
    version = (
        db.query(DatasetVersion)
        .filter(
            DatasetVersion.id == version_id,
            DatasetVersion.dataset_id == dataset.id,
            DatasetVersion.uploaded_by == current_user.id,
        )
        .first()
    )

    if version is None:
        raise HTTPException(
            status_code=404,
            detail="Dataset version not found",
        )

    # 3. Resolve the authenticated user's storage directory.
    user_directory = (
        file_service.STORAGE_ROOT / str(current_user.id)
    ).resolve()

    # 4. Resolve the stored version file path.
    target_path = Path(version.file_path).resolve()

    # 5. Prevent directory traversal and cross-user file access.
    try:
        target_path.relative_to(user_directory)
    except ValueError:
        raise HTTPException(
            status_code=404,
            detail="Dataset version file not found",
        )

    # 6. Verify that the physical file exists.
    if not target_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Dataset version file not found",
        )

    # 7. Determine a safe download filename.
    stored_filename = target_path.name

    schema_info = version.schema_info or {}
    original_filename = schema_info.get("file_name")

    if (
        isinstance(original_filename, str)
        and original_filename
        and Path(original_filename).name == original_filename
    ):
        download_filename = original_filename
    else:
        download_filename = stored_filename

    # 8. Return the processed version as a download.
    return FileResponse(
        path=target_path,
        filename=download_filename,
        media_type="application/octet-stream",
    )
