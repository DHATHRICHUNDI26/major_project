
import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database.session import Base


class ModelAPIHealthCheck(Base):
    __tablename__ = "model_api_health_checks"

    __table_args__ = (
        CheckConstraint(
            "connection_status IN ('Healthy', 'Unavailable', 'Authentication Failed', 'Error')",
            name="ck_model_api_health_checks_status",
        ),
        CheckConstraint(
            "response_time_ms IS NULL OR response_time_ms >= 0",
            name="ck_model_api_health_checks_response_time",
        ),
        CheckConstraint(
            "http_status_code IS NULL OR "
            "(http_status_code >= 100 AND http_status_code <= 599)",
            name="ck_model_api_health_checks_http_status_code",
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

    endpoint_available: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
    )

    http_status_code: Mapped[int | None] = mapped_column(
        nullable=True,
    )

    response_time_ms: Mapped[float | None] = mapped_column(
        Numeric(10, 2),
        nullable=True,
    )

    connection_status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )

    error_details: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    checked_at: Mapped[DateTime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
