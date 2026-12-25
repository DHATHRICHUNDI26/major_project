
import uuid
from datetime import datetime
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
)


class ModelCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: str | None = None

    integration_type: Literal["file", "api"]
    ml_task: Literal["classification", "regression"]

    algorithm: str | None = Field(default=None, max_length=100)

    api_endpoint: str | None = None
    http_method: Literal["GET", "POST", "PUT", "PATCH"] | None = None

    input_schema: dict = Field(default_factory=dict)
    output_schema: dict = Field(default_factory=dict)

    preprocessing_config: dict | None = None

    @model_validator(mode="after")
    def validate_integration(self):
        if self.integration_type == "api":
            if not self.api_endpoint:
                raise ValueError(
                    "API endpoint is required for API-based models"
                )

            if not self.http_method:
                raise ValueError(
                    "HTTP method is required for API-based models"
                )

        elif self.api_endpoint or self.http_method:
            raise ValueError(
                "File-based models cannot have API endpoint settings"
            )

        return self


class ModelUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None

    algorithm: str | None = Field(default=None, max_length=100)

    api_endpoint: str | None = None
    http_method: Literal["GET", "POST", "PUT", "PATCH"] | None = None

    input_schema: dict | None = None
    output_schema: dict | None = None

    preprocessing_config: dict | None = None


class ModelResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID

    name: str
    description: str | None

    integration_type: str
    ml_task: str

    algorithm: str | None

    api_endpoint: str | None
    http_method: str | None

    input_schema: dict
    output_schema: dict

    preprocessing_config: dict | None

    current_version_id: uuid.UUID | None

    registration_status: str
    health_status: str

    created_at: datetime
    updated_at: datetime
