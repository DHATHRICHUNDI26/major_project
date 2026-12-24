
import uuid

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database.session import Base


class MLModel(Base):
    __tablename__ = "models"

    __table_args__ = (
        CheckConstraint(
            "integration_type IN ('file', 'api')",
            name="ck_models_integration_type",
        ),
        CheckConstraint(
            "ml_task IN ('classification', 'regression')",
            name="ck_models_ml_task",
        ),
        CheckConstraint(
            "registration_status IN ('Pending', 'Active', 'Failed')",
            name="ck_models_registration_status",
        ),
        CheckConstraint(
            "health_status IN ('Healthy', 'Warning', 'Critical', 'Not Evaluated')",
            name="ck_models_health_status",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    integration_type: Mapped[str] = mapped_column(String(20), nullable=False)
    ml_task: Mapped[str] = mapped_column(String(30), nullable=False)

    algorithm: Mapped[str | None] = mapped_column(String(100), nullable=True)

    api_endpoint: Mapped[str | None] = mapped_column(Text, nullable=True)
    http_method: Mapped[str | None] = mapped_column(String(10), nullable=True)

    input_schema: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
    )

    output_schema: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
    )

    preprocessing_config: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
    )

    current_version_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey(
            "model_versions.id",
            use_alter=True,
            name="fk_models_current_version_id",
        ),
        nullable=True,
    )

    registration_status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="Pending",
        server_default=text("'Pending'"),
    )

    health_status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="Not Evaluated",
        server_default=text("'Not Evaluated'"),
    )

    created_at: Mapped[DateTime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    updated_at: Mapped[DateTime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
