
from uuid import UUID

from sqlalchemy.orm import Session

from app.models.dataset import Dataset
from app.schemas.dataset import DatasetCreate, DatasetUpdate


def create_dataset(
    db: Session,
    user_id: UUID,
    dataset_data: DatasetCreate,
) -> Dataset:

    dataset = Dataset(
        user_id=user_id,
        name=dataset_data.name,
        description=dataset_data.description,
    )

    db.add(dataset)
    db.commit()
    db.refresh(dataset)

    return dataset


def get_user_datasets(
    db: Session,
    user_id: UUID,
) -> list[Dataset]:

    return (
        db.query(Dataset)
        .filter(Dataset.user_id == user_id)
        .order_by(Dataset.created_at.desc())
        .all()
    )


def get_user_dataset(
    db: Session,
    dataset_id: UUID,
    user_id: UUID,
) -> Dataset | None:

    return (
        db.query(Dataset)
        .filter(
            Dataset.id == dataset_id,
            Dataset.user_id == user_id,
        )
        .first()
    )


def update_dataset(
    db: Session,
    dataset: Dataset,
    dataset_data: DatasetUpdate,
) -> Dataset:

    update_data = dataset_data.model_dump(exclude_unset=True)

    for field, value in update_data.items():
        if field == "name" and value is None:
            continue

        setattr(dataset, field, value)

    db.commit()
    db.refresh(dataset)

    return dataset


def delete_dataset(
    db: Session,
    dataset: Dataset,
) -> None:

    try:
        db.delete(dataset)
        db.commit()

    except Exception:
        db.rollback()
        raise