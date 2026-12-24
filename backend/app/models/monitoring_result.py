
import uuid

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Numeric,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database.session import Base


class MonitoringResult(Base):
    __tablename__ = "monitoring_results"

    __table_args__ = (
        UniqueConstraint(
            "monitoring_job_id",
            name="uq_monitoring_results_monitoring_job_id",
        ),
        CheckConstraint(
            "health_score IS NULL OR (health_score >= 0 AND health_score <= 100)",
            name="ck_monitoring_results_health_score",
        ),
        CheckConstraint(
            "health_status IN ('Healthy', 'Warning', 'Critical')",
            name="ck_monitoring_results_health_status",
        ),
        CheckConstraint(
            "performance_status IN ('Evaluated', 'Not Evaluated')",
            name="ck_monitoring_results_performance_status",
        ),
        CheckConstraint(
            "total_records IS NULL OR total_records >= 0",
            name="ck_monitoring_results_total_records_nonnegative",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    monitoring_job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("monitoring_jobs.id", ondelete="CASCADE"),
        nullable=False,
    )

    model_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("models.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    health_score: Mapped[float | None] = mapped_column(
        Numeric(5, 2),
        nullable=True,
    )

    health_status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    data_drift_detected: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
    )

    data_drift_details: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
    )

    data_quality_details: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
    )

    performance_metrics: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
    )

    prediction_details: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
    )

    api_metrics: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
    )

    performance_status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="Not Evaluated",
        server_default=text("'Not Evaluated'"),
    )

    total_records: Mapped[int | None] = mapped_column(
        BigInteger,
        nullable=True,
    )

    created_at: Mapped[DateTime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
