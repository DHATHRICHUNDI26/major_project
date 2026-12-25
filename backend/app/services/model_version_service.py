import uuid
from datetime import datetime, timezone


from sqlalchemy.orm import Session

from app.models.model import MLModel
from app.models.model_version import ModelVersion

def get_model_versions(
    db: Session,
    model_id: uuid.UUID,
    user_id: uuid.UUID,
) -> list[ModelVersion]:
    return (
        db.query(ModelVersion)
        .join(
            MLModel,
            ModelVersion.model_id == MLModel.id,
        )
        .filter(
            MLModel.id == model_id,
            MLModel.user_id == user_id,
        )
        .order_by(ModelVersion.version_number.desc())
        .all()
    )


def get_model_version(
    db: Session,
    model_id: uuid.UUID,
    version_id: uuid.UUID,
    user_id: uuid.UUID,
) -> ModelVersion | None:
    return (
        db.query(ModelVersion)
        .join(
            MLModel,
            ModelVersion.model_id == MLModel.id,
        )
        .filter(
            ModelVersion.id == version_id,
            ModelVersion.model_id == model_id,
            MLModel.user_id == user_id,
        )
        .first()
    )
def get_active_model_version(
    db: Session,
    model_id: uuid.UUID,
    user_id: uuid.UUID,
) -> ModelVersion | None:
    """
    Retrieve the current Active version of a file-based model.

    The model must belong to the specified user.
    """

    model = (
        db.query(MLModel)
        .filter(
            MLModel.id == model_id,
            MLModel.user_id == user_id,
        )
        .first()
    )

    if model is None:
        return None

    if model.integration_type != "file":
        return None

    if model.current_version_id is None:
        return None

    version = (
        db.query(ModelVersion)
        .filter(
            ModelVersion.id == model.current_version_id,
            ModelVersion.model_id == model.id,
            ModelVersion.version_status == "Active",
        )
        .first()
    )

    if version is None or version.version_status != "Active":
        return None

    return version
def create_model_version(
    db: Session,
    model_id: uuid.UUID,
    user_id: uuid.UUID,
    model_file_path: str,
    version_name: str | None = None,
) -> ModelVersion:
    try:
        # Lock the parent model to prevent concurrent version numbering.
        model = (
            db.query(MLModel)
            .filter(
                MLModel.id == model_id,
                MLModel.user_id == user_id,
            )
            .with_for_update()
            .first()
        )

        if model is None:
            raise ValueError("Model not found")

        if model.integration_type != "file":
            raise ValueError(
                "New versions can only be uploaded for file-based models"
            )

        if not model_file_path:
            raise ValueError("Model file is required")

        # Find the latest existing version.
        latest_version = (
            db.query(ModelVersion)
            .filter(
                ModelVersion.model_id == model.id
            )
            .order_by(
                ModelVersion.version_number.desc()
            )
            .first()
        )

        next_version_number = (
            latest_version.version_number + 1
            if latest_version
            else 1
        )

        new_version = ModelVersion(
            model_id=model.id,
            version_number=next_version_number,
            version_name=version_name,
            algorithm=model.algorithm,
            model_file_path=model_file_path,
            preprocessing_config=model.preprocessing_config,
            version_status="Candidate",
        )

        db.add(new_version)
        db.commit()
        db.refresh(new_version)

        return new_version

    except Exception:
        db.rollback()
        raise
def promote_model_version(
    db: Session,
    model_id: uuid.UUID,
    version_id: uuid.UUID,
    user_id: uuid.UUID,
) -> ModelVersion:
    try:
        # Lock the parent model to prevent concurrent promotions.
        model = (
            db.query(MLModel)
            .filter(
                MLModel.id == model_id,
                MLModel.user_id == user_id,
            )
            .with_for_update()
            .first()
        )

        if model is None:
            raise ValueError("Model not found")

        if model.integration_type != "file":
            raise ValueError(
                "Only file-based models support version promotion"
            )

        # Retrieve and lock the selected version.
        selected_version = (
            db.query(ModelVersion)
            .filter(
                ModelVersion.id == version_id,
                ModelVersion.model_id == model.id,
            )
            .with_for_update()
            .first()
        )

        if selected_version is None:
            raise ValueError("Model version not found")

        if selected_version.version_status not in (
            "Candidate",
            "Rejected",
        ):
            raise ValueError(
                "Only Candidate or Rejected versions can be promoted"
            )

        # Find the currently active version.
        active_version = (
            db.query(ModelVersion)
            .filter(
                ModelVersion.model_id == model.id,
                ModelVersion.version_status == "Active",
            )
            .with_for_update()
            .first()
        )

        # Demote the previous active version first.
        if active_version is not None:
            active_version.version_status = "Candidate"
            db.flush()

        # Promote the selected version.
        selected_version.version_status = "Active"
        selected_version.promoted_at = datetime.now(timezone.utc)

        model.current_version_id = selected_version.id
        model.health_status = "Not Evaluated"

        db.commit()
        db.refresh(selected_version)

        return selected_version

    except Exception:
        db.rollback()
        raise
def reject_model_version(
    db: Session,
    model_id: uuid.UUID,
    version_id: uuid.UUID,
    user_id: uuid.UUID,
) -> ModelVersion:
    try:
        # Lock the parent model.
        model = (
            db.query(MLModel)
            .filter(
                MLModel.id == model_id,
                MLModel.user_id == user_id,
            )
            .with_for_update()
            .first()
        )

        if model is None:
            raise ValueError("Model not found")

        if model.integration_type != "file":
            raise ValueError(
                "Only file-based models support version rejection"
            )

        # Lock the selected version.
        selected_version = (
            db.query(ModelVersion)
            .filter(
                ModelVersion.id == version_id,
                ModelVersion.model_id == model.id,
            )
            .with_for_update()
            .first()
        )

        if selected_version is None:
            raise ValueError("Model version not found")

        if selected_version.version_status != "Candidate":
            raise ValueError(
                "Only Candidate versions can be rejected"
            )

        selected_version.version_status = "Rejected"

        db.commit()
        db.refresh(selected_version)

        return selected_version

    except Exception:
        db.rollback()
        raise