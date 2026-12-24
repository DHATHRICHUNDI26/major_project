
import uuid

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    Index,
    text,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database.session import Base


class ModelVersion(Base):
    __tablename__ = "model_versions"

    __table_args__ = (
        CheckConstraint(
            "version_number > 0",
            name="ck_model_versions_version_number_positive",
        ),
        CheckConstraint(
            "version_status IN ('Candidate', 'Active', 'Rejected')",
            name="ck_model_versions_version_status",
        ),
        UniqueConstraint(
            "model_id",
            "version_number",
            name="uq_model_versions_model_version",
        ),
        Index(
            "uq_model_versions_one_active_per_model",
            "model_id",
            unique=True,
            postgresql_where=text("version_status = 'Active'"),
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

    version_number: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    version_name: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )

    algorithm: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )

    model_file_path: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True,
    )

    preprocessing_config: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
    )

    metrics: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
    )

    version_status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="Candidate",
    )

    created_at: Mapped[DateTime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    promoted_at: Mapped[DateTime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
