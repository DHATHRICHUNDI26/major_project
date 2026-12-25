import uuid

from unittest.mock import MagicMock

import pytest

from app.models.model import MLModel
from app.models.model_version import ModelVersion
from app.services.model_version_service import (
    get_model_versions,
    get_model_version,
    get_active_model_version,
)
from app.models.model import MLModel

@pytest.fixture
def mock_db():
    return MagicMock()


@pytest.fixture
def user_id():
    return uuid.uuid4()


def test_get_model_versions_returns_versions_newest_first(
    mock_db,
    user_id,
):
    model_id = uuid.uuid4()

    versions = [
        ModelVersion(
            id=uuid.uuid4(),
            model_id=model_id,
            version_number=3,
        ),
        ModelVersion(
            id=uuid.uuid4(),
            model_id=model_id,
            version_number=2,
        ),
        ModelVersion(
            id=uuid.uuid4(),
            model_id=model_id,
            version_number=1,
        ),
    ]

    mock_query = mock_db.query.return_value
    mock_join = mock_query.join.return_value
    mock_filter = mock_join.filter.return_value
    mock_order = mock_filter.order_by.return_value
    mock_order.all.return_value = versions

    result = get_model_versions(
        db=mock_db,
        model_id=model_id,
        user_id=user_id,
    )

    assert result == versions

    mock_db.query.assert_called_once_with(ModelVersion)
    mock_query.join.assert_called_once()
    mock_join.filter.assert_called_once()
    mock_filter.order_by.assert_called_once()
    mock_order.all.assert_called_once()

    order_expression = mock_filter.order_by.call_args.args[0]

    assert order_expression.compare(
        ModelVersion.version_number.desc()
    )


def test_get_model_versions_returns_empty_list(
    mock_db,
    user_id,
):
    mock_order = (
        mock_db.query.return_value
        .join.return_value
        .filter.return_value
        .order_by.return_value
    )

    mock_order.all.return_value = []

    result = get_model_versions(
        db=mock_db,
        model_id=uuid.uuid4(),
        user_id=user_id,
    )

    assert result == []


def test_get_model_version_returns_matching_version(
    mock_db,
    user_id,
):
    model_id = uuid.uuid4()
    version_id = uuid.uuid4()

    version = ModelVersion(
        id=version_id,
        model_id=model_id,
        version_number=2,
    )

    mock_filter = (
        mock_db.query.return_value
        .join.return_value
        .filter
    )

    mock_filter.return_value.first.return_value = version

    result = get_model_version(
        db=mock_db,
        model_id=model_id,
        version_id=version_id,
        user_id=user_id,
    )

    assert result == version

    mock_db.query.assert_called_once_with(ModelVersion)
    mock_db.query.return_value.join.assert_called_once()
    mock_filter.assert_called_once()

    filter_args = mock_filter.call_args.args

    assert len(filter_args) == 3

    assert filter_args[0].left.compare(
        ModelVersion.__table__.c.id
    )
    assert filter_args[0].right.value == version_id

    assert filter_args[1].left.compare(
        ModelVersion.__table__.c.model_id
    )
    assert filter_args[1].right.value == model_id

    assert filter_args[2].left.compare(
        MLModel.__table__.c.user_id
    )
    assert filter_args[2].right.value == user_id


def test_get_model_version_returns_none_when_not_found(
    mock_db,
    user_id,
):
    mock_filter = (
        mock_db.query.return_value
        .join.return_value
        .filter
    )

    mock_filter.return_value.first.return_value = None

    result = get_model_version(
        db=mock_db,
        model_id=uuid.uuid4(),
        version_id=uuid.uuid4(),
        user_id=user_id,
    )

    assert result is None

def configure_version_creation(
    mock_db,
    model,
    latest_version=None,
):
    model_query = MagicMock()
    version_query = MagicMock()

    mock_db.query.side_effect = [
        model_query,
        version_query,
    ]

    (
        model_query.filter.return_value
        .with_for_update.return_value
        .first.return_value
    ) = model

    (
        version_query.filter.return_value
        .order_by.return_value
        .first.return_value
    ) = latest_version


def test_create_model_version_success(
    mock_db,
    user_id,
):
    from app.services.model_version_service import (
        create_model_version,
    )

    model = MLModel(
        id=uuid.uuid4(),
        user_id=user_id,
        name="Random Forest",
        integration_type="file",
        algorithm="RandomForestClassifier",
        preprocessing_config={"scaling": "standard"},
    )

    latest_version = ModelVersion(
        id=uuid.uuid4(),
        model_id=model.id,
        version_number=2,
        version_status="Active",
    )

    configure_version_creation(
        mock_db,
        model,
        latest_version,
    )

    result = create_model_version(
        db=mock_db,
        model_id=model.id,
        user_id=user_id,
        model_file_path="uploads/models/test/new.pkl",
        version_name="Experiment 3",
    )

    assert result.version_number == 3
    assert result.version_name == "Experiment 3"
    assert result.version_status == "Candidate"
    assert result.model_file_path == "uploads/models/test/new.pkl"
    assert result.algorithm == "RandomForestClassifier"
    assert result.preprocessing_config == {"scaling": "standard"}

    assert model.current_version_id is None

    mock_db.commit.assert_called_once()
    mock_db.refresh.assert_called_once_with(result)


def test_create_first_version_when_no_previous_version(
    mock_db,
    user_id,
):
    from app.services.model_version_service import (
        create_model_version,
    )

    model = MLModel(
        id=uuid.uuid4(),
        user_id=user_id,
        name="New Model",
        integration_type="file",
    )

    configure_version_creation(mock_db, model)

    result = create_model_version(
        db=mock_db,
        model_id=model.id,
        user_id=user_id,
        model_file_path="uploads/models/test/model.pkl",
    )

    assert result.version_number == 1
    assert result.version_status == "Candidate"


def test_create_model_version_rejects_api_model(
    mock_db,
    user_id,
):
    from app.services.model_version_service import (
        create_model_version,
    )

    model = MLModel(
        id=uuid.uuid4(),
        user_id=user_id,
        name="API Model",
        integration_type="api",
    )

    mock_db.query.return_value.filter.return_value \
        .with_for_update.return_value.first.return_value = model

    with pytest.raises(
        ValueError,
        match="file-based models",
    ):
        create_model_version(
            db=mock_db,
            model_id=model.id,
            user_id=user_id,
            model_file_path="uploads/models/test/model.pkl",
        )

    mock_db.commit.assert_not_called()
    mock_db.rollback.assert_called_once()


def test_create_model_version_rejects_unknown_model(
    mock_db,
    user_id,
):
    from app.services.model_version_service import (
        create_model_version,
    )

    (
        mock_db.query.return_value
        .filter.return_value
        .with_for_update.return_value
        .first.return_value
    ) = None

    with pytest.raises(
        ValueError,
        match="Model not found",
    ):
        create_model_version(
            db=mock_db,
            model_id=uuid.uuid4(),
            user_id=user_id,
            model_file_path="uploads/models/test/model.pkl",
        )

    mock_db.commit.assert_not_called()
    mock_db.rollback.assert_called_once()


def test_create_model_version_rejects_empty_file_path(
    mock_db,
    user_id,
):
    from app.services.model_version_service import (
        create_model_version,
    )

    model = MLModel(
        id=uuid.uuid4(),
        user_id=user_id,
        name="My Model",
        integration_type="file",
    )

    (
        mock_db.query.return_value
        .filter.return_value
        .with_for_update.return_value
        .first.return_value
    ) = model

    with pytest.raises(
        ValueError,
        match="Model file is required",
    ):
        create_model_version(
            db=mock_db,
            model_id=model.id,
            user_id=user_id,
            model_file_path="",
        )

    mock_db.commit.assert_not_called()
    mock_db.rollback.assert_called_once()


def test_create_model_version_rolls_back_on_database_failure(
    mock_db,
    user_id,
):
    from app.services.model_version_service import (
        create_model_version,
    )

    model = MLModel(
        id=uuid.uuid4(),
        user_id=user_id,
        name="My Model",
        integration_type="file",
    )

    configure_version_creation(mock_db, model)

    mock_db.commit.side_effect = RuntimeError(
        "Database commit failed"
    )

    with pytest.raises(
        RuntimeError,
        match="Database commit failed",
    ):
        create_model_version(
            db=mock_db,
            model_id=model.id,
            user_id=user_id,
            model_file_path="uploads/models/test/model.pkl",
        )

    mock_db.rollback.assert_called_once()

def configure_promotion(
    mock_db,
    model,
    selected_version,
    active_version,
):
    model_query = MagicMock()
    selected_query = MagicMock()
    active_query = MagicMock()

    mock_db.query.side_effect = [
        model_query,
        selected_query,
        active_query,
    ]

    (
        model_query.filter.return_value
        .with_for_update.return_value
        .first.return_value
    ) = model

    (
        selected_query.filter.return_value
        .with_for_update.return_value
        .first.return_value
    ) = selected_version

    (
        active_query.filter.return_value
        .with_for_update.return_value
        .first.return_value
    ) = active_version


def test_promote_candidate_version(
    mock_db,
    user_id,
):
    from app.services.model_version_service import (
        promote_model_version,
    )

    model_id = uuid.uuid4()

    model = MLModel(
        id=model_id,
        user_id=user_id,
        name="My Model",
        integration_type="file",
        health_status="Warning",
    )

    old_active = ModelVersion(
        id=uuid.uuid4(),
        model_id=model_id,
        version_number=1,
        version_status="Active",
    )

    candidate = ModelVersion(
        id=uuid.uuid4(),
        model_id=model_id,
        version_number=2,
        version_status="Candidate",
    )

    configure_promotion(
        mock_db,
        model,
        candidate,
        old_active,
    )

    result = promote_model_version(
        db=mock_db,
        model_id=model_id,
        version_id=candidate.id,
        user_id=user_id,
    )

    assert result == candidate
    assert candidate.version_status == "Active"
    assert candidate.promoted_at is not None

    assert old_active.version_status == "Candidate"

    assert model.current_version_id == candidate.id
    assert model.health_status == "Not Evaluated"

    mock_db.flush.assert_called_once()
    mock_db.commit.assert_called_once()
    mock_db.refresh.assert_called_once_with(candidate)


def test_promote_rejected_version(
    mock_db,
    user_id,
):
    from app.services.model_version_service import (
        promote_model_version,
    )

    model_id = uuid.uuid4()

    model = MLModel(
        id=model_id,
        user_id=user_id,
        name="My Model",
        integration_type="file",
    )

    old_active = ModelVersion(
        id=uuid.uuid4(),
        model_id=model_id,
        version_number=1,
        version_status="Active",
    )

    rejected = ModelVersion(
        id=uuid.uuid4(),
        model_id=model_id,
        version_number=2,
        version_status="Rejected",
    )

    configure_promotion(
        mock_db,
        model,
        rejected,
        old_active,
    )

    result = promote_model_version(
        db=mock_db,
        model_id=model_id,
        version_id=rejected.id,
        user_id=user_id,
    )

    assert result.version_status == "Active"
    assert old_active.version_status == "Candidate"
    assert model.current_version_id == rejected.id
    mock_db.commit.assert_called_once()


def test_promote_version_when_no_active_version_exists(
    mock_db,
    user_id,
):
    from app.services.model_version_service import (
        promote_model_version,
    )

    model_id = uuid.uuid4()

    model = MLModel(
        id=model_id,
        user_id=user_id,
        name="My Model",
        integration_type="file",
    )

    candidate = ModelVersion(
        id=uuid.uuid4(),
        model_id=model_id,
        version_number=1,
        version_status="Candidate",
    )

    configure_promotion(
        mock_db,
        model,
        candidate,
        None,
    )

    result = promote_model_version(
        db=mock_db,
        model_id=model_id,
        version_id=candidate.id,
        user_id=user_id,
    )

    assert result.version_status == "Active"
    assert model.current_version_id == candidate.id
    mock_db.flush.assert_not_called()
    mock_db.commit.assert_called_once()



@pytest.mark.parametrize(
    "version_status",
    ["Active"],
)
def test_promote_invalid_version_status(
    mock_db,
    user_id,
    version_status,
):
    from app.services.model_version_service import (
        promote_model_version,
    )

    model_id = uuid.uuid4()

    model = MLModel(
        id=model_id,
        user_id=user_id,
        name="My Model",
        integration_type="file",
    )

    version = ModelVersion(
        id=uuid.uuid4(),
        model_id=model_id,
        version_number=1,
        version_status=version_status,
    )

    model_query = MagicMock()
    version_query = MagicMock()

    mock_db.query.side_effect = [
        model_query,
        version_query,
    ]

    (
        model_query.filter.return_value
        .with_for_update.return_value
        .first.return_value
    ) = model

    (
        version_query.filter.return_value
        .with_for_update.return_value
        .first.return_value
    ) = version

    with pytest.raises(
        ValueError,
        match="Only Candidate or Rejected",
    ):
        promote_model_version(
            db=mock_db,
            model_id=model_id,
            version_id=version.id,
            user_id=user_id,
        )

    mock_db.commit.assert_not_called()
    mock_db.rollback.assert_called_once()



def test_promote_version_rejects_unknown_model(
    mock_db,
    user_id,
):
    from app.services.model_version_service import (
        promote_model_version,
    )

    (
        mock_db.query.return_value
        .filter.return_value
        .with_for_update.return_value
        .first.return_value
    ) = None

    with pytest.raises(
        ValueError,
        match="Model not found",
    ):
        promote_model_version(
            db=mock_db,
            model_id=uuid.uuid4(),
            version_id=uuid.uuid4(),
            user_id=user_id,
        )

    mock_db.commit.assert_not_called()
    mock_db.rollback.assert_called_once()


def test_promote_version_rejects_unknown_version(
    mock_db,
    user_id,
):
    from app.services.model_version_service import (
        promote_model_version,
    )

    model_id = uuid.uuid4()

    model = MLModel(
        id=model_id,
        user_id=user_id,
        name="My Model",
        integration_type="file",
    )

    model_query = MagicMock()
    version_query = MagicMock()

    mock_db.query.side_effect = [
        model_query,
        version_query,
    ]

    (
        model_query.filter.return_value
        .with_for_update.return_value
        .first.return_value
    ) = model

    (
        version_query.filter.return_value
        .with_for_update.return_value
        .first.return_value
    ) = None

    with pytest.raises(
        ValueError,
        match="Model version not found",
    ):
        promote_model_version(
            db=mock_db,
            model_id=model_id,
            version_id=uuid.uuid4(),
            user_id=user_id,
        )

    mock_db.commit.assert_not_called()
    mock_db.rollback.assert_called_once()


def test_promotion_rolls_back_on_database_failure(
    mock_db,
    user_id,
):
    from app.services.model_version_service import (
        promote_model_version,
    )

    model_id = uuid.uuid4()

    model = MLModel(
        id=model_id,
        user_id=user_id,
        name="My Model",
        integration_type="file",
    )

    old_active = ModelVersion(
        id=uuid.uuid4(),
        model_id=model_id,
        version_number=1,
        version_status="Active",
    )

    candidate = ModelVersion(
        id=uuid.uuid4(),
        model_id=model_id,
        version_number=2,
        version_status="Candidate",
    )

    configure_promotion(
        mock_db,
        model,
        candidate,
        old_active,
    )

    mock_db.commit.side_effect = RuntimeError(
        "Database commit failed"
    )

    with pytest.raises(
        RuntimeError,
        match="Database commit failed",
    ):
        promote_model_version(
            db=mock_db,
            model_id=model_id,
            version_id=candidate.id,
            user_id=user_id,
        )

    mock_db.rollback.assert_called_once()
def test_promote_version_rejects_api_model(
    mock_db,
    user_id,
):
    from app.services.model_version_service import (
        promote_model_version,
    )

    model = MLModel(
        id=uuid.uuid4(),
        user_id=user_id,
        name="API Model",
        integration_type="api",
    )

    (
        mock_db.query.return_value
        .filter.return_value
        .with_for_update.return_value
        .first.return_value
    ) = model

    with pytest.raises(
        ValueError,
        match="Only file-based models",
    ):
        promote_model_version(
            db=mock_db,
            model_id=model.id,
            version_id=uuid.uuid4(),
            user_id=user_id,
        )

    mock_db.commit.assert_not_called()
    mock_db.rollback.assert_called_once()

def configure_rejection(
    mock_db,
    model,
    selected_version,
):
    model_query = MagicMock()
    version_query = MagicMock()

    mock_db.query.side_effect = [
        model_query,
        version_query,
    ]

    (
        model_query.filter.return_value
        .with_for_update.return_value
        .first.return_value
    ) = model

    (
        version_query.filter.return_value
        .with_for_update.return_value
        .first.return_value
    ) = selected_version
def test_reject_candidate_version(
    mock_db,
    user_id,
):
    from app.services.model_version_service import (
        reject_model_version,
    )

    model_id = uuid.uuid4()

    model = MLModel(
        id=model_id,
        user_id=user_id,
        name="My Model",
        integration_type="file",
        health_status="Healthy",
    )

    candidate = ModelVersion(
        id=uuid.uuid4(),
        model_id=model_id,
        version_number=2,
        version_status="Candidate",
    )

    configure_rejection(
        mock_db,
        model,
        candidate,
    )

    original_current_version = uuid.uuid4()
    model.current_version_id = original_current_version

    result = reject_model_version(
        db=mock_db,
        model_id=model_id,
        version_id=candidate.id,
        user_id=user_id,
    )

    assert result == candidate
    assert candidate.version_status == "Rejected"

    # Rejection must not affect the active version or health.
    assert model.current_version_id == original_current_version
    assert model.health_status == "Healthy"

    mock_db.commit.assert_called_once()
    mock_db.refresh.assert_called_once_with(candidate)
def test_reject_version_rejects_unknown_model(
    mock_db,
    user_id,
):
    from app.services.model_version_service import reject_model_version

    mock_db.query.return_value.filter.return_value \
        .with_for_update.return_value.first.return_value = None

    with pytest.raises(ValueError, match="Model not found"):
        reject_model_version(
            mock_db,
            uuid.uuid4(),
            uuid.uuid4(),
            user_id,
        )

    mock_db.commit.assert_not_called()
    mock_db.rollback.assert_called_once()
def test_reject_version_rejects_unknown_version(
    mock_db,
    user_id,
):
    from app.services.model_version_service import reject_model_version

    model = MLModel(
        id=uuid.uuid4(),
        user_id=user_id,
        name="My Model",
        integration_type="file",
    )

    configure_rejection(mock_db, model, None)

    with pytest.raises(ValueError, match="Model version not found"):
        reject_model_version(
            mock_db,
            model.id,
            uuid.uuid4(),
            user_id,
        )

    mock_db.commit.assert_not_called()
    mock_db.rollback.assert_called_once()
@pytest.mark.parametrize("status", ["Active", "Rejected"])
def test_reject_version_rejects_invalid_status(
    mock_db,
    user_id,
    status,
):
    from app.services.model_version_service import reject_model_version

    model = MLModel(
        id=uuid.uuid4(),
        user_id=user_id,
        name="My Model",
        integration_type="file",
    )

    version = ModelVersion(
        id=uuid.uuid4(),
        model_id=model.id,
        version_number=1,
        version_status=status,
    )

    configure_rejection(mock_db, model, version)

    with pytest.raises(
        ValueError,
        match="Only Candidate versions can be rejected",
    ):
        reject_model_version(
            mock_db,
            model.id,
            version.id,
            user_id,
        )

    mock_db.commit.assert_not_called()
    mock_db.rollback.assert_called_once()
def test_reject_version_rejects_api_model(
    mock_db,
    user_id,
):
    from app.services.model_version_service import reject_model_version

    model = MLModel(
        id=uuid.uuid4(),
        user_id=user_id,
        name="API Model",
        integration_type="api",
    )

    mock_db.query.return_value.filter.return_value \
        .with_for_update.return_value.first.return_value = model

    with pytest.raises(
        ValueError,
        match="Only file-based models",
    ):
        reject_model_version(
            mock_db,
            model.id,
            uuid.uuid4(),
            user_id,
        )

    mock_db.commit.assert_not_called()
    mock_db.rollback.assert_called_once()
def test_rejection_rolls_back_on_database_failure(
    mock_db,
    user_id,
):
    from app.services.model_version_service import reject_model_version

    model = MLModel(
        id=uuid.uuid4(),
        user_id=user_id,
        name="My Model",
        integration_type="file",
    )

    candidate = ModelVersion(
        id=uuid.uuid4(),
        model_id=model.id,
        version_number=2,
        version_status="Candidate",
    )

    configure_rejection(mock_db, model, candidate)

    mock_db.commit.side_effect = RuntimeError(
        "Database commit failed"
    )

    with pytest.raises(
        RuntimeError,
        match="Database commit failed",
    ):
        reject_model_version(
            mock_db,
            model.id,
            candidate.id,
            user_id,
        )

    mock_db.rollback.assert_called_once()
def test_get_active_model_version_returns_current_active_version(
    mock_db,
    user_id,
):
    model_id = uuid.uuid4()
    version_id = uuid.uuid4()

    model = MLModel(
        id=model_id,
        user_id=user_id,
        name="My Model",
        integration_type="file",
        current_version_id=version_id,
    )

    version = ModelVersion(
        id=version_id,
        model_id=model_id,
        version_number=2,
        version_status="Active",
    )

    mock_db.query.return_value.filter.return_value.first.side_effect = [
        model,
        version,
    ]

    result = get_active_model_version(
        db=mock_db,
        model_id=model_id,
        user_id=user_id,
    )

    assert result == version
    assert result.version_status == "Active"
    assert mock_db.query.call_count == 2


def test_get_active_model_version_returns_none_without_current_version(
    mock_db,
    user_id,
):
    model = MLModel(
        id=uuid.uuid4(),
        user_id=user_id,
        name="My Model",
        integration_type="file",
        current_version_id=None,
    )

    mock_db.query.return_value.filter.return_value.first.return_value = model

    result = get_active_model_version(
        db=mock_db,
        model_id=model.id,
        user_id=user_id,
    )

    assert result is None
    assert mock_db.query.call_count == 1


def test_get_active_model_version_returns_none_when_version_not_active(
    mock_db,
    user_id,
):
    model_id = uuid.uuid4()
    version_id = uuid.uuid4()

    model = MLModel(
        id=model_id,
        user_id=user_id,
        name="My Model",
        integration_type="file",
        current_version_id=version_id,
    )

    version = ModelVersion(
        id=version_id,
        model_id=model_id,
        version_number=2,
        version_status="Candidate",
    )

    mock_db.query.return_value.filter.return_value.first.side_effect = [
        model,
        version,
    ]

    result = get_active_model_version(
        db=mock_db,
        model_id=model_id,
        user_id=user_id,
    )

    assert result is None