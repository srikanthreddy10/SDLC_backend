"""
Tests for State Machine & Event Recording functionality
Tests idempotency, phase transitions, event recording, and Redis locks
"""

import pytest
import json
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from unittest.mock import Mock, patch, MagicMock

from models import Feature, User, StateEvent, IdempotencyKey
from state_machine import (
    IdempotencyManager,
    StateEventRecorder,
    PhaseTransitionManager,
    PHASE_NAMES,
    VALID_EVENT_TYPES,
)
from error_handler import (
    ValidationError,
    ConflictError,
    InternalServerError,
    ErrorCode,
)
from redis_client import DistributedLock


# Fixtures
@pytest.fixture
def mock_db():
    """Create mock database session"""
    return Mock(spec=Session)


@pytest.fixture
def sample_user():
    """Create sample user"""
    return User(
        user_id="user-123",
        email="test@example.com",
        roles=["PM"],
        is_active=True,
    )


@pytest.fixture
def sample_feature(sample_user):
    """Create sample feature"""
    return Feature(
        feature_id="feature-123",
        name="Test Feature",
        description="Test feature description",
        owner_id=sample_user.user_id,
        current_phase=1,
        status="phase-1-in-progress",
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )


# IdempotencyManager Tests
class TestIdempotencyManager:
    """Tests for IdempotencyManager"""

    def test_generate_key(self):
        """Test idempotency key generation"""
        key1 = IdempotencyManager.generate_key(
            webhook_source="n8n",
            event_type="phase_completed",
            feature_id="feature-123",
            payload={"phase": 1},
        )

        key2 = IdempotencyManager.generate_key(
            webhook_source="n8n",
            event_type="phase_completed",
            feature_id="feature-123",
            payload={"phase": 1},
        )

        # Same inputs should produce same key
        assert key1 == key2
        assert len(key1) == 64  # SHA-256 hex length

    def test_generate_key_different_payloads(self):
        """Test that different payloads produce different keys"""
        key1 = IdempotencyManager.generate_key(
            webhook_source="n8n",
            event_type="phase_completed",
            feature_id="feature-123",
            payload={"phase": 1},
        )

        key2 = IdempotencyManager.generate_key(
            webhook_source="n8n",
            event_type="phase_completed",
            feature_id="feature-123",
            payload={"phase": 2},
        )

        assert key1 != key2

    def test_check_idempotency_not_found(self, mock_db):
        """Test checking idempotency when key doesn't exist"""
        mock_db.query.return_value.filter.return_value.first.return_value = None

        result = IdempotencyManager.check_idempotency(
            db=mock_db,
            key="test-key",
        )

        assert result is None

    def test_check_idempotency_completed(self, mock_db):
        """Test checking idempotency when already completed"""
        completed_record = IdempotencyKey(
            key="test-key",
            status="completed",
            result={"feature_id": "feature-123"},
        )

        mock_db.query.return_value.filter.return_value.first.return_value = completed_record

        result = IdempotencyManager.check_idempotency(
            db=mock_db,
            key="test-key",
        )

        assert result == {"feature_id": "feature-123"}

    def test_check_idempotency_processing_timeout(self, mock_db):
        """Test checking idempotency when processing has timed out"""
        old_time = datetime.utcnow() - timedelta(seconds=60)
        processing_record = IdempotencyKey(
            key="test-key",
            status="processing",
            created_at=old_time,
        )

        mock_db.query.return_value.filter.return_value.first.return_value = processing_record

        result = IdempotencyManager.check_idempotency(
            db=mock_db,
            key="test-key",
            timeout_seconds=30,
        )

        assert result is None

    def test_check_idempotency_processing_not_timeout(self, mock_db):
        """Test checking idempotency when still processing"""
        recent_time = datetime.utcnow() - timedelta(seconds=5)
        processing_record = IdempotencyKey(
            key="test-key",
            status="processing",
            created_at=recent_time,
        )

        mock_db.query.return_value.filter.return_value.first.return_value = processing_record

        with pytest.raises(ConflictError) as exc_info:
            IdempotencyManager.check_idempotency(
                db=mock_db,
                key="test-key",
                timeout_seconds=30,
            )

        assert exc_info.value.status_code == 202

    def test_create_idempotency_record(self, mock_db):
        """Test creating idempotency record"""
        mock_db.query.return_value.filter.return_value.first.return_value = None

        result = IdempotencyManager.create_idempotency_record(
            db=mock_db,
            key="test-key",
            ttl_days=7,
        )

        assert result is True
        mock_db.add.assert_called_once()
        mock_db.commit.assert_called_once()

    def test_create_idempotency_record_already_exists(self, mock_db):
        """Test creating idempotency record when already exists"""
        existing_record = IdempotencyKey(key="test-key", status="processing")
        mock_db.query.return_value.filter.return_value.first.return_value = existing_record

        result = IdempotencyManager.create_idempotency_record(
            db=mock_db,
            key="test-key",
        )

        assert result is False

    def test_mark_completed(self, mock_db):
        """Test marking idempotency record as completed"""
        record = IdempotencyKey(
            key="test-key",
            status="processing",
        )

        mock_db.query.return_value.filter.return_value.first.return_value = record

        result = IdempotencyManager.mark_completed(
            db=mock_db,
            key="test-key",
            result={"feature_id": "feature-123"},
        )

        assert result is True
        assert record.status == "completed"
        assert record.result == {"feature_id": "feature-123"}
        mock_db.commit.assert_called_once()


# StateEventRecorder Tests
class TestStateEventRecorder:
    """Tests for StateEventRecorder"""

    def test_record_event(self, mock_db, sample_feature):
        """Test recording a state event"""
        mock_db.add = Mock()
        mock_db.flush = Mock()

        event = StateEventRecorder.record_event(
            db=mock_db,
            feature_id=sample_feature.feature_id,
            phase=1,
            event_type="llm_generated",
            user_id="user-123",
            payload={"artifact": "test"},
        )

        assert event.feature_id == sample_feature.feature_id
        assert event.phase == 1
        assert event.event_type == "llm_generated"
        assert event.user_id == "user-123"
        assert event.payload == {"artifact": "test"}
        mock_db.add.assert_called_once()
        mock_db.flush.assert_called_once()

    def test_record_event_invalid_type(self, mock_db, sample_feature):
        """Test recording event with invalid type"""
        with pytest.raises(ValidationError) as exc_info:
            StateEventRecorder.record_event(
                db=mock_db,
                feature_id=sample_feature.feature_id,
                phase=1,
                event_type="invalid_event_type",
            )

        assert exc_info.value.error_code == ErrorCode.VALIDATION_ERROR

    def test_record_event_invalid_phase(self, mock_db, sample_feature):
        """Test recording event with invalid phase"""
        with pytest.raises(ValidationError) as exc_info:
            StateEventRecorder.record_event(
                db=mock_db,
                feature_id=sample_feature.feature_id,
                phase=10,
                event_type="llm_generated",
            )

        assert exc_info.value.error_code == ErrorCode.VALIDATION_ERROR

    def test_get_feature_events(self, mock_db, sample_feature):
        """Test retrieving feature events"""
        events = [
            StateEvent(
                event_id="event-1",
                feature_id=sample_feature.feature_id,
                phase=1,
                event_type="llm_generated",
                timestamp=datetime.utcnow(),
            ),
            StateEvent(
                event_id="event-2",
                feature_id=sample_feature.feature_id,
                phase=1,
                event_type="pr_created",
                timestamp=datetime.utcnow(),
            ),
        ]

        # Mock the query chain properly
        mock_query = MagicMock()
        mock_db.query.return_value = mock_query
        mock_query.filter.return_value = mock_query
        mock_query.order_by.return_value = mock_query
        mock_query.limit.return_value.all.return_value = events

        result = StateEventRecorder.get_feature_events(
            db=mock_db,
            feature_id=sample_feature.feature_id,
        )

        assert len(result) == 2
        assert result[0].event_type == "llm_generated"
        assert result[1].event_type == "pr_created"


# PhaseTransitionManager Tests
class TestPhaseTransitionManager:
    """Tests for PhaseTransitionManager"""

    def test_can_transition_to_next_phase_valid(self, mock_db, sample_feature):
        """Test checking if feature can transition to next phase"""
        sample_feature.status = "phase-1-approved"

        result = PhaseTransitionManager.can_transition_to_next_phase(
            db=mock_db,
            feature=sample_feature,
        )

        assert result is True

    def test_can_transition_to_next_phase_not_approved(self, mock_db, sample_feature):
        """Test checking transition when phase not approved"""
        sample_feature.status = "phase-1-in-progress"

        result = PhaseTransitionManager.can_transition_to_next_phase(
            db=mock_db,
            feature=sample_feature,
        )

        assert result is False

    def test_can_transition_to_next_phase_final_phase(self, mock_db, sample_feature):
        """Test checking transition at final phase"""
        sample_feature.current_phase = 7
        sample_feature.status = "phase-7-approved"

        result = PhaseTransitionManager.can_transition_to_next_phase(
            db=mock_db,
            feature=sample_feature,
        )

        assert result is False

    @patch('state_machine.DistributedLock')
    def test_approve_phase(self, mock_lock_class, mock_db, sample_feature):
        """Test approving a phase"""
        mock_lock = MagicMock()
        mock_lock.acquire.return_value = True
        mock_lock_class.return_value = mock_lock

        mock_db.execute = Mock()
        mock_db.flush = Mock()
        mock_db.commit = Mock()

        result = PhaseTransitionManager.approve_phase(
            db=mock_db,
            feature=sample_feature,
            user_id="user-123",
        )

        assert result is True
        assert sample_feature.status == "phase-1-approved"
        mock_lock.acquire.assert_called_once()
        mock_lock.release.assert_called_once()

    @patch('state_machine.DistributedLock')
    def test_approve_phase_lock_failed(self, mock_lock_class, mock_db, sample_feature):
        """Test approving phase when lock acquisition fails"""
        mock_lock = MagicMock()
        mock_lock.acquire.return_value = False
        mock_lock_class.return_value = mock_lock

        with pytest.raises(ConflictError):
            PhaseTransitionManager.approve_phase(
                db=mock_db,
                feature=sample_feature,
                user_id="user-123",
            )

    @patch('state_machine.DistributedLock')
    def test_transition_to_next_phase(self, mock_lock_class, mock_db, sample_feature):
        """Test transitioning to next phase"""
        sample_feature.status = "phase-1-approved"

        mock_lock = MagicMock()
        mock_lock.acquire.return_value = True
        mock_lock_class.return_value = mock_lock

        mock_db.execute = Mock()
        mock_db.flush = Mock()
        mock_db.commit = Mock()

        result = PhaseTransitionManager.transition_to_next_phase(
            db=mock_db,
            feature=sample_feature,
            user_id="user-123",
        )

        assert result is True
        assert sample_feature.current_phase == 2
        assert sample_feature.status == "phase-2-in-progress"
        mock_lock.release.assert_called_once()

    @patch('state_machine.DistributedLock')
    def test_transition_to_next_phase_not_approved(self, mock_lock_class, mock_db, sample_feature):
        """Test transitioning when phase not approved"""
        sample_feature.status = "phase-1-in-progress"

        mock_lock = MagicMock()
        mock_lock.acquire.return_value = True
        mock_lock_class.return_value = mock_lock

        with pytest.raises(ValidationError):
            PhaseTransitionManager.transition_to_next_phase(
                db=mock_db,
                feature=sample_feature,
                user_id="user-123",
            )

    @patch('state_machine.DistributedLock')
    def test_reject_phase(self, mock_lock_class, mock_db, sample_feature):
        """Test rejecting a phase"""
        mock_db.execute = Mock()
        mock_db.flush = Mock()
        mock_db.commit = Mock()

        result = PhaseTransitionManager.reject_phase(
            db=mock_db,
            feature=sample_feature,
            reason="Needs more details",
            user_id="user-123",
        )

        assert result is True
        # Status should remain in-progress
        assert sample_feature.status == "phase-1-in-progress"
        mock_db.commit.assert_called_once()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
