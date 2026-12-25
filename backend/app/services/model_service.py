
import uuid
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models.model import MLModel
from app.models.model_version import ModelVersion
from app.schemas.model import ModelCreate


def register_model(
    db: Session,
    user_id: uuid.UUID,
    model_data: ModelCreate,
    model_file_path: str | None = None,
) -> MLModel:
    """
    Register a new file-based or API-based model.

    File-based models receive an initial Active ModelVersion.
    API-based models are registered without a ModelVersion.
    """

    if model_data.integration_type == "file":
        if not model_file_path:
            raise ValueError(
                "Model file is required for file-based registration"
            )

    elif model_file_path is not None:
        raise ValueError(
            "API-based models cannot have an uploaded model file"
        )

    model = MLModel(
        user_id=user_id,
        name=model_data.name,
        description=model_data.description,
        integration_type=model_data.integration_type,
        ml_task=model_data.ml_task,
        algorithm=model_data.algorithm,
        api_endpoint=model_data.api_endpoint,
        http_method=model_data.http_method,
        input_schema=model_data.input_schema,
        output_schema=model_data.output_schema,
        preprocessing_config=model_data.preprocessing_config,
        registration_status="Active",
        health_status="Not Evaluated",
    )

    try:
        # 1. Create the model record.
        db.add(model)
        db.flush()

        # 2. Create the initial version for file-based models.
        if model_data.integration_type == "file":

            initial_version = ModelVersion(
                model_id=model.id,
                version_number=1,
                algorithm=model_data.algorithm,
                model_file_path=model_file_path,
                preprocessing_config=(
                    model_data.preprocessing_config
                ),
                version_status="Active",
                promoted_at=datetime.now(timezone.utc),
            )

            db.add(initial_version)
            db.flush()

            # 3. Set the current active version.
            model.current_version_id = initial_version.id

        # 4. Commit the registration transaction.
        db.commit()
        db.refresh(model)

        return model

    except Exception:
        db.rollback()
        raise

def get_user_models(
    db: Session,
    user_id: uuid.UUID,
) -> list[MLModel]:
    """
    Retrieve all models belonging to a specific user.
    """

    return (
        db.query(MLModel)
        .filter(MLModel.user_id == user_id)
        .order_by(MLModel.created_at.desc())
        .all()
    )


def get_user_model(
    db: Session,
    model_id: uuid.UUID,
    user_id: uuid.UUID,
) -> MLModel | None:
    """
    Retrieve a model only if it belongs to the specified user.
    """

    return (
        db.query(MLModel)
        .filter(
            MLModel.id == model_id,
            MLModel.user_id == user_id,
        )
        .first()
    )
