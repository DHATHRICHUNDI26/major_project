
import uuid
from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from app.schemas.prediction import (
    PredictionRequest,
    PredictionResponse,
)


def test_prediction_request_creation():
    request = PredictionRequest(
        input_features={
            "age": 35,
            "income": 50000,
        }
    )

    assert request.input_features["age"] == 35
    assert request.input_features["income"] == 50000


def test_prediction_request_rejects_empty_features():
    with pytest.raises(ValidationError):
        PredictionRequest(input_features={})


def test_prediction_request_rejects_missing_features():
    with pytest.raises(ValidationError):
        PredictionRequest()


def test_prediction_response_creation():
    prediction_id = uuid.uuid4()
    model_id = uuid.uuid4()
    version_id = uuid.uuid4()
    predicted_at = datetime.now(timezone.utc)

    response = PredictionResponse(
        id=prediction_id,
        model_id=model_id,
        model_version_id=version_id,
        incoming_batch_id=None,
        input_features={"age": 35},
        prediction={"prediction": 1},
        predicted_at=predicted_at,
    )

    assert response.id == prediction_id
    assert response.model_id == model_id
    assert response.model_version_id == version_id
    assert response.incoming_batch_id is None
    assert response.prediction == {"prediction": 1}


def test_prediction_response_allows_api_model_without_version():
    response = PredictionResponse(
        id=uuid.uuid4(),
        model_id=uuid.uuid4(),
        model_version_id=None,
        incoming_batch_id=None,
        input_features={"age": 35},
        prediction={"prediction": 1},
        predicted_at=datetime.now(timezone.utc),
    )

    assert response.model_version_id is None
