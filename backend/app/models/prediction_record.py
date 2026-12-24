
import uuid

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    String,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database.session import Base


class PredictionRecord(Base):
    __tablename__ = "prediction_records"

    __table_args__ = (
        CheckConstraint(
            "label_status IN ('Pending', 'Received')",
            name="ck_prediction_records_label_status",
        ),
        CheckConstraint(
            """
            (label_status = 'Pending'
                AND actual_label IS NULL
                AND actual_label_received_at IS NULL)
            OR
            (label_status = 'Received'
                AND actual_label IS NOT NULL
                AND actual_label_received_at IS NOT NULL)
            """,
            name="ck_prediction_records_label_consistency",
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

    model_version_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("model_versions.id", ondelete="SET NULL"),
        nullable=True,
    )

    incoming_batch_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("incoming_batches.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    input_features: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
    )

    prediction: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
    )

    actual_label: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
    )

    label_status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="Pending",
        server_default=text("'Pending'"),
    )

    predicted_at: Mapped[DateTime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    actual_label_received_at: Mapped[DateTime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    created_at: Mapped[DateTime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
