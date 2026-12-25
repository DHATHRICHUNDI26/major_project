
import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class PredictionRequest(BaseModel):
    input_features: dict[str, Any] = Field(
        ...,
        min_length=1,
    )


class PredictionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    model_id: uuid.UUID
    model_version_id: uuid.UUID | None
    incoming_batch_id: uuid.UUID | None

    input_features: dict[str, Any]
    prediction: dict[str, Any]

    predicted_at: datetime
