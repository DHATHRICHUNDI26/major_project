
import uuid

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database.session import Base


class MonitoringJob(Base):
    __tablename__ = "monitoring_jobs"

    __table_args__ = (
        CheckConstraint(
            "trigger_type IN ('CSV Upload', 'Scheduled', 'Manual', 'Production API')",
            name="ck_monitoring_jobs_trigger_type",
        ),
        CheckConstraint(
            "status IN ('Pending', 'Running', 'Completed', 'Failed', 'Cancelled')",
            name="ck_monitoring_jobs_status",
        ),
        CheckConstraint(
            "total_records IS NULL OR total_records >= 0",
            name="ck_monitoring_jobs_total_records_nonnegative",
        ),
        CheckConstraint(
            "processed_records >= 0",
            name="ck_monitoring_jobs_processed_records_nonnegative",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    model_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("models.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    dataset_version_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("dataset_versions.id", ondelete="SET NULL"),
        nullable=True,
    )

    incoming_batch_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("incoming_batches.id", ondelete="SET NULL"),
        nullable=True,
    )

    trigger_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )

    celery_task_id: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="Pending",
        server_default=text("'Pending'"),
    )

    total_records: Mapped[int | None] = mapped_column(
        BigInteger,
        nullable=True,
    )

    processed_records: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
        default=0,
        server_default=text("0"),
    )

    started_at: Mapped[DateTime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    completed_at: Mapped[DateTime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    error_message: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    created_at: Mapped[DateTime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
