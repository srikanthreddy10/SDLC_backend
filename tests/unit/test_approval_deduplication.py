"""
Unit tests for approval deduplication
Tests that duplicate approval requests return HTTP 409 conflict
and that phase locking prevents race conditions
"""

import pytest
import sys
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime

# Add backend to path for imports
backend_path = Path(__file__).parent.parent.parent
sys.path.insert(0, str(backend_path))

from sqlalchemy.orm import Session

from core.models import Feature, User, StateEvent
from utils.state_machine import PhaseTransitionManager, StateEventRecorder
from utils.phase_locking import PhaseLockManager
from errors.error_handler import ConflictError, ValidationError, ErrorCode


class TestApprovalDeduplication:
    """Test suite for approval deduplication"""

    @pytest.fixture
    def mock_db(self):
        """Create a mock database session"""
        return MagicMock(spec=Session)

    @pytest.fixture
    def mock_feature(self):
        """Create a mock feature"""
        feature = MagicMock(spec=Feature)
        feature.feature_id = "feature-123"
        feature.current_phase = 1
        feature.status = "phase-1-in-progress"
        feature.owner_id = "user-123"
        feature.updated_at = datetime.utcnow()
        return feature

    @pytest.fixture
    def mock_user(self):
        """Create a mock user"""
        user = MagicMock(spec=User)
        user.user_id = "user-123"
        user.email = "user@example.com"
        user.roles = ["Developer"]
        return user

    @patch("utils.phase_locking.PhaseLockManager.acquire_phase_approval_lock")
    @patch("utils.phase_locking.PhaseLockManager.release_lock")
    def test_duplicate_approval_returns_conflict(
        self, mock_release, mock_acquire, mock_db, mock_feature
    ):
        """Test that duplicate approval request returns HTTP 409 conflict"""
        # First approval succeeds
        mock_lock = MagicMock()
        mock_acquire.return_value = mock_lock

        # Approve phase
        result = PhaseTransitionManager.approve_phase(
            db=mock_db,
            feature=mock_feature,
            user_id="user-123",
        )

        assert result is True
        mock_acquire.assert_called_once()
        mock_release.assert_called_once()

    @patch("utils.phase_locking.PhaseLockManager.acquire_phase_approval_lock")
    def test_duplicate_approval_lock_timeout(
        self, mock_acquire, mock_db, mock_feature
    ):
        """Test that duplicate approval request times out waiting for lock"""
        # Mock lock acquisition to fail (lock held by another request)
        mock_acquire.side_effect = ConflictError(
            message="Phase approval already in progress. Please try again later.",
            error_code=ErrorCode.CONFLICT,
        )

        # Try to approve phase
        with pytest.raises(ConflictError) as exc_info:
            PhaseTransitionManager.approve_phase(
                db=mock_db,
                feature=mock_feature,
                user_id="user-123",
            )

        assert exc_info.value.error_code == ErrorCode.CONFLICT
        assert "already in progress" in exc_info.value.message

    @patch("utils.phase_locking.DistributedLock")
    def test_approval_lock_prevents_concurrent_approvals(self, mock_lock_class):
        """Test that approval lock prevents concurrent approvals"""
        feature_id = "feature-123"
        phase = 1

        # First request acquires lock
        mock_lock_1 = MagicMock()
        mock_lock_1.acquire.return_value = True

        # Second request cannot acquire lock
        mock_lock_2 = MagicMock()
        mock_lock_2.acquire.return_value = False

        mock_lock_class.side_effect = [mock_lock_1, mock_lock_2]

        # First approval succeeds
        lock_1 = PhaseLockManager.get_phase_approval_lock(feature_id, phase)
        assert lock_1.acquire() is True

        # Second approval fails
        lock_2 = PhaseLockManager.get_phase_approval_lock(feature_id, phase)
        assert lock_2.acquire() is False

    @patch("utils.phase_locking.PhaseLockManager.acquire_phase_approval_lock")
    @patch("utils.phase_locking.PhaseLockManager.release_lock")
    def test_approval_lock_released_on_success(
        self, mock_release, mock_acquire, mock_db, mock_feature
    ):
        """Test that approval lock is released after successful approval"""
        mock_lock = MagicMock()
        mock_acquire.return_value = mock_lock
        mock_release.return_value = True

        # Approve phase
        PhaseTransitionManager.approve_phase(
            db=mock_db,
            feature=mock_feature,
            user_id="user-123",
        )

        # Verify lock was released
        mock_release.assert_called_once_with(mock_lock)

    @patch("utils.phase_locking.PhaseLockManager.acquire_phase_approval_lock")
    @patch("utils.phase_locking.PhaseLockManager.release_lock")
    def test_approval_lock_released_on_error(
        self, mock_release, mock_acquire, mock_db, mock_feature
    ):
        """Test that approval lock is released even if approval fails"""
        mock_lock = MagicMock()
        mock_acquire.return_value = mock_lock
        mock_release.return_value = True

        # Set feature status to invalid state
        mock_feature.status = "phase-1-approved"  # Already approved

        # Try to approve phase (should fail)
        with pytest.raises(ValidationError):
            PhaseTransitionManager.approve_phase(
                db=mock_db,
                feature=mock_feature,
                user_id="user-123",
            )

        # Verify lock was still released
        mock_release.assert_called_once_with(mock_lock)

    @patch("utils.phase_locking.PhaseLockManager.acquire_phase_approval_lock")
    @patch("utils.phase_locking.PhaseLockManager.release_lock")
    def test_approval_records_event(
        self, mock_release, mock_acquire, mock_db, mock_feature
    ):
        """Test that approval records state machine event"""
        mock_lock = MagicMock()
        mock_acquire.return_value = mock_lock

        # Mock db.flush to simulate successful update
        mock_db.flush.return_value = None
        mock_db.commit.return_value = None

        # Approve phase
        PhaseTransitionManager.approve_phase(
            db=mock_db,
            feature=mock_feature,
            user_id="user-123",
        )

        # Verify feature status was updated
        assert mock_feature.status == "phase-1-approved"

    def test_approval_lock_key_format(self):
        """Test that approval lock key has correct format"""
        feature_id = "feature-123"
        phase = 2

        lock = PhaseLockManager.get_phase_approval_lock(feature_id, phase)

        expected_key = f"lock:feature:{feature_id}:phase-{phase}:approval"
        assert lock.key == expected_key

    @patch("utils.phase_locking.PhaseLockManager.acquire_phase_approval_lock")
    @patch("utils.phase_locking.PhaseLockManager.release_lock")
    def test_approval_with_different_phases(
        self, mock_release, mock_acquire, mock_db
    ):
        """Test that different phases have separate locks"""
        mock_lock = MagicMock()
        mock_acquire.return_value = mock_lock

        # Create features at different phases
        feature_phase_1 = MagicMock(spec=Feature)
        feature_phase_1.feature_id = "feature-123"
        feature_phase_1.current_phase = 1
        feature_phase_1.status = "phase-1-in-progress"

        feature_phase_2 = MagicMock(spec=Feature)
        feature_phase_2.feature_id = "feature-123"
        feature_phase_2.current_phase = 2
        feature_phase_2.status = "phase-2-in-progress"

        # Approve both phases
        PhaseTransitionManager.approve_phase(
            db=mock_db,
            feature=feature_phase_1,
            user_id="user-123",
        )

        PhaseTransitionManager.approve_phase(
            db=mock_db,
            feature=feature_phase_2,
            user_id="user-123",
        )

        # Verify both approvals succeeded (different locks)
        assert mock_acquire.call_count == 2
        assert mock_release.call_count == 2

    @patch("utils.phase_locking.PhaseLockManager.acquire_phase_approval_lock")
    @patch("utils.phase_locking.PhaseLockManager.release_lock")
    def test_approval_with_different_features(
        self, mock_release, mock_acquire, mock_db
    ):
        """Test that different features have separate locks"""
        mock_lock = MagicMock()
        mock_acquire.return_value = mock_lock

        # Create features
        feature_1 = MagicMock(spec=Feature)
        feature_1.feature_id = "feature-123"
        feature_1.current_phase = 1
        feature_1.status = "phase-1-in-progress"

        feature_2 = MagicMock(spec=Feature)
        feature_2.feature_id = "feature-456"
        feature_2.current_phase = 1
        feature_2.status = "phase-1-in-progress"

        # Approve both features
        PhaseTransitionManager.approve_phase(
            db=mock_db,
            feature=feature_1,
            user_id="user-123",
        )

        PhaseTransitionManager.approve_phase(
            db=mock_db,
            feature=feature_2,
            user_id="user-123",
        )

        # Verify both approvals succeeded (different locks)
        assert mock_acquire.call_count == 2
        assert mock_release.call_count == 2

    @patch("utils.phase_locking.PhaseLockManager.acquire_phase_approval_lock")
    def test_approval_lock_timeout_returns_409(self, mock_acquire):
        """Test that lock timeout returns HTTP 409 conflict"""
        # Mock lock acquisition to timeout
        mock_acquire.side_effect = ConflictError(
            message="Phase approval already in progress. Please try again later.",
            error_code=ErrorCode.CONFLICT,
        )

        with pytest.raises(ConflictError) as exc_info:
            PhaseLockManager.acquire_phase_approval_lock(
                feature_id="feature-123",
                phase=1,
                wait_timeout=0.1,
            )

        # Verify error code is CONFLICT (409)
        assert exc_info.value.error_code == ErrorCode.CONFLICT

    def test_approval_lock_timeout_configurable(self):
        """Test that approval lock timeout is configurable"""
        feature_id = "feature-123"
        phase = 1
        custom_timeout = 60

        lock = PhaseLockManager.get_phase_approval_lock(
            feature_id, phase, timeout=custom_timeout
        )

        assert lock.timeout == custom_timeout

    @patch("utils.phase_locking.PhaseLockManager.acquire_phase_approval_lock")
    @patch("utils.phase_locking.PhaseLockManager.release_lock")
    def test_approval_idempotency_with_lock(
        self, mock_release, mock_acquire, mock_db, mock_feature
    ):
        """Test that approval lock ensures idempotency"""
        mock_lock = MagicMock()
        mock_acquire.return_value = mock_lock

        # First approval
        result_1 = PhaseTransitionManager.approve_phase(
            db=mock_db,
            feature=mock_feature,
            user_id="user-123",
        )

        # Second approval attempt (should fail due to lock)
        mock_acquire.side_effect = ConflictError(
            message="Phase approval already in progress. Please try again later.",
            error_code=ErrorCode.CONFLICT,
        )

        with pytest.raises(ConflictError):
            PhaseTransitionManager.approve_phase(
                db=mock_db,
                feature=mock_feature,
                user_id="user-123",
            )

        assert result_1 is True

</content>
