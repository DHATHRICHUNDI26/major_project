
import uuid

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Numeric,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database.session import Base


class Experiment(Base):
    __tablename__ = "experiments"

    __table_args__ = (
        CheckConstraint(
            "experiment_status IN ('Pending', 'Running', 'Completed', 'Failed')",
            name="ck_experiments_status",
        ),
        CheckConstraint(
            "execution_time IS NULL OR execution_time >= 0",
            name="ck_experiments_execution_time",
        ),
        UniqueConstraint(
            "resulting_model_version_id",
            name="uq_experiments_resulting_model_version_id",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    optimization_job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("optimization_jobs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    algorithm: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    hyperparameters: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
    )

    training_metrics: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
    )

    validation_metrics: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
    )

    test_metrics: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
    )

    model_file_path: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True,
    )

    experiment_status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="Pending",
    )

    execution_time: Mapped[float | None] = mapped_column(
        Numeric(10, 2),
        nullable=True,
    )

    mlflow_run_id: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    resulting_model_version_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("model_versions.id", ondelete="SET NULL"),
        nullable=True,
    )

    created_at: Mapped[DateTime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
