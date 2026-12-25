
import json
import uuid

from json import JSONDecodeError

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    UploadFile,
    status,
)
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.schemas.model import ModelCreate, ModelResponse
from app.services import model_file_service
from app.services.model_service import (
    register_model,
    get_user_models,
    get_user_model,
)
from app.schemas.model_version import ModelVersionResponse

from app.services.model_version_service import (
    get_model_versions,
    get_model_version,
    create_model_version,
    promote_model_version,
    reject_model_version,
)

router = APIRouter(
    prefix="/models",
    tags=["Models"],
)


@router.post(
    "/file",
    response_model=ModelResponse,
    status_code=status.HTTP_201_CREATED,
)
async def register_file_model(
    file: UploadFile = File(...),
    model_data: str = Form(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Upload and register a file-based ML model."""

    # 1. Parse the model metadata.
    try:
        parsed_data = json.loads(model_data)
        validated_data = ModelCreate(**parsed_data)

    except (JSONDecodeError, ValidationError, TypeError):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid model registration data",
        )

    # 2. Verify integration type.
    if validated_data.integration_type != "file":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File registration requires integration_type='file'",
        )

    # 3. Save the uploaded model file.
    try:
        file_path, _ = await model_file_service.save_uploaded_model(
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
            detail="Model file upload failed",
        )

    # 4. Register the model in the database.
    try:
        model = register_model(
            db=db,
            user_id=current_user.id,
            model_data=validated_data,
            model_file_path=file_path,
        )

        return model

    except Exception:
        # Remove uploaded file if database registration fails.
        try:
            model_file_service.delete_uploaded_model(
                file_path=file_path,
                user_id=current_user.id,
            )
        except (OSError, ValueError):
            pass

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Model registration failed",
        )


@router.post(
    "/api",
    response_model=ModelResponse,
    status_code=status.HTTP_201_CREATED,
)
def register_api_model(
    model_data: ModelCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Register an externally hosted API-based ML model."""

    if model_data.integration_type != "api":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="API registration requires integration_type='api'",
        )

    try:
        return register_model(
            db=db,
            user_id=current_user.id,
            model_data=model_data,
        )

    except Exception:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Model registration failed",
        )


@router.get(
    "",
    response_model=list[ModelResponse],
)
def list_models(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List models belonging to the authenticated user."""

    return get_user_models(
        db=db,
        user_id=current_user.id,
    )


@router.get(
    "/{model_id}",
    response_model=ModelResponse,
)
def get_model_details(
    model_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Retrieve a model belonging to the authenticated user."""

    model = get_user_model(
        db=db,
        model_id=model_id,
        user_id=current_user.id,
    )

    if model is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Model not found",
        )

    return model
@router.get(
    "/{model_id}/versions",
    response_model=list[ModelVersionResponse],
)
def list_model_versions(
    model_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List versions belonging to the authenticated user's model."""

    return get_model_versions(
        db=db,
        model_id=model_id,
        user_id=current_user.id,
    )
@router.get(
    "/{model_id}/versions/{version_id}",
    response_model=ModelVersionResponse,
)
def get_model_version_details(
    model_id: uuid.UUID,
    version_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Retrieve a specific version belonging to the user's model."""

    version = get_model_version(
        db=db,
        model_id=model_id,
        version_id=version_id,
        user_id=current_user.id,
    )

    if version is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Model version not found",
        )

    return version

@router.post(
    "/{model_id}/versions",
    response_model=ModelVersionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_model_version(
    model_id: uuid.UUID,
    file: UploadFile = File(...),
    version_name: str | None = Form(None, max_length=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Upload a new Candidate version for a file-based model."""

    # 1. Verify model ownership before accepting the upload.
    model = get_user_model(
        db=db,
        model_id=model_id,
        user_id=current_user.id,
    )

    if model is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Model not found",
        )

    if model.integration_type != "file":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New versions can only be uploaded for file-based models",
        )

    # 2. Save the uploaded model file.
    try:
        file_path, _ = await model_file_service.save_uploaded_model(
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
            detail="Model file upload failed",
        )

    # 3. Create the new Candidate version.
    try:
        return create_model_version(
            db=db,
            model_id=model_id,
            user_id=current_user.id,
            model_file_path=file_path,
            version_name=version_name,
        )

    except ValueError as exc:
        try:
            model_file_service.delete_uploaded_model(
                file_path=file_path,
                user_id=current_user.id,
            )
        except (OSError, ValueError):
            pass

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )

    except Exception:
        try:
            model_file_service.delete_uploaded_model(
                file_path=file_path,
                user_id=current_user.id,
            )
        except (OSError, ValueError):
            pass

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Model version registration failed",
        )

@router.post(
    "/{model_id}/versions/{version_id}/promote",
    response_model=ModelVersionResponse,
)
def promote_version(
    model_id: uuid.UUID,
    version_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Promote a model version to Active."""

    try:
        return promote_model_version(
            db=db,
            model_id=model_id,
            version_id=version_id,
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
            detail="Model version promotion failed",
        )


@router.post(
    "/{model_id}/versions/{version_id}/reject",
    response_model=ModelVersionResponse,
)
def reject_version(
    model_id: uuid.UUID,
    version_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Reject a Candidate model version."""

    try:
        return reject_model_version(
            db=db,
            model_id=model_id,
            version_id=version_id,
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
            detail="Model version rejection failed",
        )