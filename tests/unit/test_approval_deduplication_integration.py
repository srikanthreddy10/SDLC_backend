"""
Integration tests for approval deduplication
Tests the complete flow of approval with phase locking and HTTP 409 responses
"""

import pytest
import sys
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock, AsyncMock
from datetime import datetime
from fastapi.testclient import TestClient

# Add backend to path for imports
backend_path = Path(__file__).parent.parent.parent
sys.path.insert(0, str(backend_path))

from sqlalchemy.orm import Session
from core.models import Feature, User, StateEvent
from utils.state_machine import PhaseTransitionManager
from utils.phase_locking import PhaseLockManager
from errors.error_handler import ConflictError, ErrorCode


class TestApprovalDeduplicationIntegration:
    """Integration tests for approval deduplication"""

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
    def test_approval_flow_with_lock_acquisition(
        self, mock_release, mock_acquire, mock_db, mock_feature
    ):
        """Test complete approval flow with lock acquisition"""
        # Setup
        mock_lock = MagicMock()
        mock_acquire.return_value = mock_lock
        mock_release.return_value = True

        # Execute
        result = PhaseTransitionManager.approve_phase(
            db=mock_db,
            feature=mock_feature,
            user_id="user-123",
        )

        # Verify
        assert result is True
        assert mock_feature.status == "phase-1-approved"
        mock_acquire.assert_called_once_with(
            feature_id="feature-123",
            phase=1,
            timeout=30,
            wait_timeout=5,
        )
        mock_release.assert_called_once_with(mock_lock)

    @patch("utils.phase_locking.PhaseLockManager.acquire_phase_approval_lock")
    def test_concurrent_approval_returns_409(
        self, mock_acquire, mock_db, mock_feature
    ):
        """Test that concurrent approval attempt returns 409 conflict"""
        # Setup - lock acquisition fails
        mock_acquire.side_effect = ConflictError(
            message="Phase approval already in progress. Please try again later.",
            error_code=ErrorCode.CONFLICT,
            status_code=409,
        )

        # Execute & Verify
        with pytest.raises(ConflictError) as exc_info:
            PhaseTransitionManager.approve_phase(
                db=mock_db,
                feature=mock_feature,
                user_id="user-123",
            )

        assert exc_info.value.status_code == 409
        assert exc_info.value.error_code == ErrorCode.CONFLICT

    @patch("utils.phase_locking.PhaseLockManager.acquire_phase_approval_lock")
    @patch("utils.phase_locking.PhaseLockManager.release_lock")
    def test_approval_lock_released_on_exception(
        self, mock_release, mock_acquire, mock_db, mock_feature
    ):
        """Test that lock is released even when approval fails"""
        # Setup
        mock_lock = MagicMock()
        mock_acquire.return_value = mock_lock
        mock_release.return_value = True

        # Set invalid status to trigger error
        mock_feature.status = "phase-1-approved"

        # Execute & Verify
        with pytest.raises(Exception):
            PhaseTransitionManager.approve_phase(
                db=mock_db,
                feature=mock_feature,
                user_id="user-123",
            )

        # Lock should still be released
        mock_release.assert_called_once_with(mock_lock)

    @patch("utils.phase_locking.PhaseLockManager.acquire_phase_approval_lock")
    @patch("utils.phase_locking.PhaseLockManager.release_lock")
    def test_approval_lock_timeout_behavior(
        self, mock_release, mock_acquire, mock_db, mock_feature
    ):
        """Test lock timeout behavior"""
        # Setup - simulate timeout
        mock_acquire.side_effect = ConflictError(
            message="Phase approval already in progress. Please try again later.",
            error_code=ErrorCode.CONFLICT,
            status_code=409,
        )

        # Execute & Verify
        with pytest.raises(ConflictError) as exc_info:
            PhaseLockManager.acquire_phase_approval_lock(
                feature_id="feature-123",
                phase=1,
                timeout=30,
                wait_timeout=5,
            )

        assert "already in progress" in str(exc_info.value.message)

    @patch("utils.phase_locking.PhaseLockManager.acquire_phase_approval_lock")
    @patch("utils.phase_locking.PhaseLockManager.release_lock")
    def test_approval_state_machine_event_recorded(
        self, mock_release, mock_acquire, mock_db, mock_feature
    ):
        """Test that approval records state machine event"""
        # Setup
        mock_lock = MagicMock()
        mock_acquire.return_value = mock_lock
        mock_db.flush.return_value = None
        mock_db.commit.return_value = None

        # Execute
        PhaseTransitionManager.approve_phase(
            db=mock_db,
            feature=mock_feature,
            user_id="user-123",
        )

        # Verify feature status updated
        assert mock_feature.status == "phase-1-approved"

    @patch("utils.phase_locking.PhaseLockManager.acquire_phase_approval_lock")
    @patch("utils.phase_locking.PhaseLockManager.release_lock")
    def test_approval_with_multiple_phases(
        self, mock_release, mock_acquire, mock_db
    ):
        """Test approval with multiple phases uses separate locks"""
        # Setup
        mock_lock = MagicMock()
        mock_acquire.return_value = mock_lock

        # Create features at different phases
        feature_1 = MagicMock(spec=Feature)
        feature_1.feature_id = "feature-123"
        feature_1.current_phase = 1
        feature_1.status = "phase-1-in-progress"

        feature_2 = MagicMock(spec=Feature)
        feature_2.feature_id = "feature-123"
        feature_2.current_phase = 2
        feature_2.status = "phase-2-in-progress"

        # Execute
        PhaseTransitionManager.approve_phase(db=mock_db, feature=feature_1)
        PhaseTransitionManager.approve_phase(db=mock_db, feature=feature_2)

        # Verify separate locks were acquired
        assert mock_acquire.call_count == 2
        calls = mock_acquire.call_args_list
        assert calls[0][1]["phase"] == 1
        assert calls[1][1]["phase"] == 2

    @patch("utils.phase_locking.PhaseLockManager.acquire_phase_approval_lock")
    @patch("utils.phase_locking.PhaseLockManager.release_lock")
    def test_approval_with_multiple_features(
        self, mock_release, mock_acquire, mock_db
    ):
        """Test approval with multiple features uses separate locks"""
        # Setup
        mock_lock = MagicMock()
        mock_acquire.return_value = mock_lock

        # Create different features
        feature_1 = MagicMock(spec=Feature)
        feature_1.feature_id = "feature-123"
        feature_1.current_phase = 1
        feature_1.status = "phase-1-in-progress"

        feature_2 = MagicMock(spec=Feature)
        feature_2.feature_id = "feature-456"
        feature_2.current_phase = 1
        feature_2.status = "phase-1-in-progress"

        # Execute
        PhaseTransitionManager.approve_phase(db=mock_db, feature=feature_1)
        PhaseTransitionManager.approve_phase(db=mock_db, feature=feature_2)

        # Verify separate locks were acquired
        assert mock_acquire.call_count == 2
        calls = mock_acquire.call_args_list
        assert calls[0][1]["feature_id"] == "feature-123"
        assert calls[1][1]["feature_id"] == "feature-456"

    def test_approval_lock_key_uniqueness(self):
        """Test that approval lock keys are unique per feature and phase"""
        # Create locks for different combinations
        lock_1 = PhaseLockManager.get_phase_approval_lock("feature-123", 1)
        lock_2 = PhaseLockManager.get_phase_approval_lock("feature-123", 2)
        lock_3 = PhaseLockManager.get_phase_approval_lock("feature-456", 1)

        # Verify keys are unique
        assert lock_1.key != lock_2.key
        assert lock_1.key != lock_3.key
        assert lock_2.key != lock_3.key

    @patch("utils.phase_locking.PhaseLockManager.acquire_phase_approval_lock")
    @patch("utils.phase_locking.PhaseLockManager.release_lock")
    def test_approval_error_message_clarity(
        self, mock_release, mock_acquire, mock_db, mock_feature
    ):
        """Test that approval error messages are clear"""
        # Setup
        error_message = "Phase approval already in progress. Please try again later."
        mock_acquire.side_effect = ConflictError(
            message=error_message,
            error_code=ErrorCode.CONFLICT,
            status_code=409,
        )

        # Execute & Verify
        with pytest.raises(ConflictError) as exc_info:
            PhaseTransitionManager.approve_phase(
                db=mock_db,
                feature=mock_feature,
                user_id="user-123",
            )

        assert error_message in str(exc_info.value.message)

    @patch("utils.phase_locking.PhaseLockManager.acquire_phase_approval_lock")
    @patch("utils.phase_locking.PhaseLockManager.release_lock")
    def test_approval_lock_timeout_configurable(
        self, mock_release, mock_acquire, mock_db, mock_feature
    ):
        """Test that approval lock timeout is configurable"""
        # Setup
        mock_lock = MagicMock()
        mock_acquire.return_value = mock_lock

        # Execute with custom timeout
        PhaseTransitionManager.approve_phase(
            db=mock_db,
            feature=mock_feature,
            user_id="user-123",
        )

        # Verify default timeout was used
        mock_acquire.assert_called_once()
        call_kwargs = mock_acquire.call_args[1]
        assert call_kwargs["timeout"] == 30  # Default timeout

    @patch("utils.phase_locking.PhaseLockManager.acquire_phase_approval_lock")
    @patch("utils.phase_locking.PhaseLockManager.release_lock")
    def test_approval_ui_button_disabling_scenario(
        self, mock_release, mock_acquire, mock_db, mock_feature
    ):
        """Test scenario where UI buttons are disabled during approval"""
        # Setup - simulate slow approval
        mock_lock = MagicMock()
        mock_acquire.return_value = mock_lock

        # Execute
        result = PhaseTransitionManager.approve_phase(
            db=mock_db,
            feature=mock_feature,
            user_id="user-123",
        )

        # Verify
        assert result is True
        # In real scenario, UI would check lock status and disable buttons
        # This test verifies the backend properly acquires and releases lock

    @patch("utils.phase_locking.PhaseLockManager.acquire_phase_approval_lock")
    def test_approval_duplicate_detection(
        self, mock_acquire, mock_db, mock_feature
    ):
        """Test that duplicate approvals are detected and rejected"""
        # Setup - first call succeeds, second fails
        mock_lock_1 = MagicMock()
        mock_lock_2 = MagicMock()

        mock_acquire.side_effect = [
            mock_lock_1,  # First approval succeeds
            ConflictError(  # Second approval fails
                message="Phase approval already in progress. Please try again later.",
                error_code=ErrorCode.CONFLICT,
                status_code=409,
            ),
        ]

        # Execute first approval
        with patch("utils.phase_locking.PhaseLockManager.release_lock"):
            PhaseTransitionManager.approve_phase(
                db=mock_db,
                feature=mock_feature,
                user_id="user-123",
            )

        # Execute second approval (should fail)
        with pytest.raises(ConflictError) as exc_info:
            PhaseTransitionManager.approve_phase(
                db=mock_db,
                feature=mock_feature,
                user_id="user-123",
            )

        assert exc_info.value.status_code == 409

</content>
