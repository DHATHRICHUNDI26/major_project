
import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class ModelVersionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    model_id: uuid.UUID

    version_number: int
    version_name: str | None
    algorithm: str | None

    preprocessing_config: dict | None
    metrics: dict | None

    version_status: str

    created_at: datetime
    promoted_at: datetime | None
