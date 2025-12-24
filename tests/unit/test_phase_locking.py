"""
Unit tests for phase transition locking service
Tests distributed lock acquisition, release, and timeout handling
"""

import pytest
import time
from unittest.mock import Mock, patch, MagicMock

from utils.phase_locking import PhaseLockManager
from errors.error_handler import ConflictError, ErrorCode


class TestPhaseLockManager:
    """Test suite for PhaseLockManager"""

    def test_get_phase_transition_lock(self):
        """Test getting a phase transition lock"""
        feature_id = "feature-123"
        lock = PhaseLockManager.get_phase_transition_lock(feature_id)
        
        assert lock is not None
        assert lock.key == f"lock:feature:{feature_id}:phase-transition"
        assert lock.timeout == PhaseLockManager.DEFAULT_LOCK_TIMEOUT

    def test_get_phase_transition_lock_with_custom_timeout(self):
        """Test getting a phase transition lock with custom timeout"""
        feature_id = "feature-123"
        custom_timeout = 60
        lock = PhaseLockManager.get_phase_transition_lock(feature_id, timeout=custom_timeout)
        
        assert lock.timeout == custom_timeout

    def test_get_phase_approval_lock(self):
        """Test getting a phase approval lock"""
        feature_id = "feature-123"
        phase = 2
        lock = PhaseLockManager.get_phase_approval_lock(feature_id, phase)
        
        assert lock is not None
        assert lock.key == f"lock:feature:{feature_id}:phase-{phase}:approval"
        assert lock.timeout == PhaseLockManager.DEFAULT_LOCK_TIMEOUT

    def test_get_phase_approval_lock_with_custom_timeout(self):
        """Test getting a phase approval lock with custom timeout"""
        feature_id = "feature-123"
        phase = 2
        custom_timeout = 45
        lock = PhaseLockManager.get_phase_approval_lock(
            feature_id, phase, timeout=custom_timeout
        )
        
        assert lock.timeout == custom_timeout

    @patch("utils.phase_locking.DistributedLock")
    def test_acquire_phase_transition_lock_success(self, mock_lock_class):
        """Test successful phase transition lock acquisition"""
        feature_id = "feature-123"
        
        # Mock the lock to return True on acquire
        mock_lock = MagicMock()
        mock_lock.acquire.return_value = True
        mock_lock_class.return_value = mock_lock
        
        lock = PhaseLockManager.acquire_phase_transition_lock(feature_id)
        
        assert lock is not None
        mock_lock.acquire.assert_called_once()

    @patch("utils.phase_locking.DistributedLock")
    def test_acquire_phase_transition_lock_timeout(self, mock_lock_class):
        """Test phase transition lock acquisition timeout"""
        feature_id = "feature-123"
        
        # Mock the lock to always return False (lock held by another process)
        mock_lock = MagicMock()
        mock_lock.acquire.return_value = False
        mock_lock_class.return_value = mock_lock
        
        with pytest.raises(ConflictError) as exc_info:
            PhaseLockManager.acquire_phase_transition_lock(
                feature_id,
                wait_timeout=0.1,  # Short timeout for testing
            )
        
        assert exc_info.value.error_code == ErrorCode.CONFLICT
        assert "already in progress" in exc_info.value.message

    @patch("utils.phase_locking.DistributedLock")
    def test_acquire_phase_approval_lock_success(self, mock_lock_class):
        """Test successful phase approval lock acquisition"""
        feature_id = "feature-123"
        phase = 2
        
        # Mock the lock to return True on acquire
        mock_lock = MagicMock()
        mock_lock.acquire.return_value = True
        mock_lock_class.return_value = mock_lock
        
        lock = PhaseLockManager.acquire_phase_approval_lock(feature_id, phase)
        
        assert lock is not None
        mock_lock.acquire.assert_called_once()

    @patch("utils.phase_locking.DistributedLock")
    def test_acquire_phase_approval_lock_timeout(self, mock_lock_class):
        """Test phase approval lock acquisition timeout"""
        feature_id = "feature-123"
        phase = 2
        
        # Mock the lock to always return False
        mock_lock = MagicMock()
        mock_lock.acquire.return_value = False
        mock_lock_class.return_value = mock_lock
        
        with pytest.raises(ConflictError) as exc_info:
            PhaseLockManager.acquire_phase_approval_lock(
                feature_id,
                phase,
                wait_timeout=0.1,  # Short timeout for testing
            )
        
        assert exc_info.value.error_code == ErrorCode.CONFLICT
        assert "already in progress" in exc_info.value.message

    @patch("utils.phase_locking.get_redis")
    def test_check_lock_status_locked(self, mock_get_redis):
        """Test checking lock status when lock is held"""
        feature_id = "feature-123"
        
        # Mock Redis client
        mock_redis = MagicMock()
        mock_redis.get.return_value = "some-token"
        mock_redis.ttl.return_value = 25
        mock_get_redis.return_value = mock_redis
        
        status = PhaseLockManager.check_lock_status(feature_id)
        
        assert status["locked"] is True
        assert status["ttl_seconds"] == 25

    @patch("utils.phase_locking.get_redis")
    def test_check_lock_status_not_locked(self, mock_get_redis):
        """Test checking lock status when lock is not held"""
        feature_id = "feature-123"
        
        # Mock Redis client
        mock_redis = MagicMock()
        mock_redis.get.return_value = None
        mock_redis.ttl.return_value = -2
        mock_get_redis.return_value = mock_redis
        
        status = PhaseLockManager.check_lock_status(feature_id)
        
        assert status["locked"] is False
        assert status["ttl_seconds"] is None

    @patch("utils.phase_locking.get_redis")
    def test_check_lock_status_with_phase(self, mock_get_redis):
        """Test checking approval lock status"""
        feature_id = "feature-123"
        phase = 2
        
        # Mock Redis client
        mock_redis = MagicMock()
        mock_redis.get.return_value = "some-token"
        mock_redis.ttl.return_value = 20
        mock_get_redis.return_value = mock_redis
        
        status = PhaseLockManager.check_lock_status(feature_id, phase)
        
        assert status["locked"] is True
        assert status["ttl_seconds"] == 20

    @patch("utils.phase_locking.get_redis")
    def test_check_lock_status_error(self, mock_get_redis):
        """Test checking lock status when Redis error occurs"""
        feature_id = "feature-123"
        
        # Mock Redis client to raise exception
        mock_redis = MagicMock()
        mock_redis.get.side_effect = Exception("Redis connection error")
        mock_get_redis.return_value = mock_redis
        
        status = PhaseLockManager.check_lock_status(feature_id)
        
        assert status["locked"] is False
        assert "error" in status

    def test_release_lock_success(self):
        """Test successful lock release"""
        mock_lock = MagicMock()
        mock_lock.release.return_value = True
        
        result = PhaseLockManager.release_lock(mock_lock)
        
        assert result is True
        mock_lock.release.assert_called_once()

    def test_release_lock_failure(self):
        """Test lock release failure"""
        mock_lock = MagicMock()
        mock_lock.release.return_value = False
        
        result = PhaseLockManager.release_lock(mock_lock)
        
        assert result is False

    def test_release_lock_exception(self):
        """Test lock release with exception"""
        mock_lock = MagicMock()
        mock_lock.release.side_effect = Exception("Redis error")
        
        result = PhaseLockManager.release_lock(mock_lock)
        
        assert result is False

    def test_extend_lock_success(self):
        """Test successful lock extension"""
        mock_lock = MagicMock()
        mock_lock.extend.return_value = True
        
        result = PhaseLockManager.extend_lock(mock_lock, additional_timeout=10)
        
        assert result is True
        mock_lock.extend.assert_called_once_with(10)

    def test_extend_lock_failure(self):
        """Test lock extension failure"""
        mock_lock = MagicMock()
        mock_lock.extend.return_value = False
        
        result = PhaseLockManager.extend_lock(mock_lock, additional_timeout=10)
        
        assert result is False

    def test_extend_lock_exception(self):
        """Test lock extension with exception"""
        mock_lock = MagicMock()
        mock_lock.extend.side_effect = Exception("Redis error")
        
        result = PhaseLockManager.extend_lock(mock_lock, additional_timeout=10)
        
        assert result is False


class TestPhaseLockDecorators:
    """Test suite for phase locking decorators"""

    @patch("utils.phase_locking.PhaseLockManager.acquire_phase_transition_lock")
    @patch("utils.phase_locking.PhaseLockManager.release_lock")
    def test_with_phase_transition_lock_decorator(
        self, mock_release, mock_acquire
    ):
        """Test phase transition lock decorator"""
        from utils.phase_locking import with_phase_transition_lock
        
        # Mock lock
        mock_lock = MagicMock()
        mock_acquire.return_value = mock_lock
        
        # Create decorated function
        @with_phase_transition_lock("feature_id")
        def test_function(feature_id: str):
            return f"processed-{feature_id}"
        
        # Call decorated function
        result = test_function(feature_id="feature-123")
        
        assert result == "processed-feature-123"
        mock_acquire.assert_called_once()
        mock_release.assert_called_once_with(mock_lock)

    @patch("utils.phase_locking.PhaseLockManager.acquire_phase_transition_lock")
    def test_with_phase_transition_lock_decorator_missing_param(self, mock_acquire):
        """Test phase transition lock decorator with missing parameter"""
        from utils.phase_locking import with_phase_transition_lock
        
        # Create decorated function
        @with_phase_transition_lock("feature_id")
        def test_function():
            return "processed"
        
        # Call decorated function without feature_id
        with pytest.raises(ValueError):
            test_function()

    @patch("utils.phase_locking.PhaseLockManager.acquire_phase_approval_lock")
    @patch("utils.phase_locking.PhaseLockManager.release_lock")
    def test_with_phase_approval_lock_decorator(
        self, mock_release, mock_acquire
    ):
        """Test phase approval lock decorator"""
        from utils.phase_locking import with_phase_approval_lock
        
        # Mock lock
        mock_lock = MagicMock()
        mock_acquire.return_value = mock_lock
        
        # Create decorated function
        @with_phase_approval_lock("feature_id", "phase")
        def test_function(feature_id: str, phase: int):
            return f"approved-{feature_id}-{phase}"
        
        # Call decorated function
        result = test_function(feature_id="feature-123", phase=2)
        
        assert result == "approved-feature-123-2"
        mock_acquire.assert_called_once()
        mock_release.assert_called_once_with(mock_lock)

    @patch("utils.phase_locking.PhaseLockManager.acquire_phase_approval_lock")
    def test_with_phase_approval_lock_decorator_missing_params(self, mock_acquire):
        """Test phase approval lock decorator with missing parameters"""
        from utils.phase_locking import with_phase_approval_lock
        
        # Create decorated function
        @with_phase_approval_lock("feature_id", "phase")
        def test_function():
            return "approved"
        
        # Call decorated function without parameters
        with pytest.raises(ValueError):
            test_function()

    @patch("utils.phase_locking.PhaseLockManager.acquire_phase_transition_lock")
    @patch("utils.phase_locking.PhaseLockManager.release_lock")
    def test_with_phase_transition_lock_decorator_exception_handling(
        self, mock_release, mock_acquire
    ):
        """Test phase transition lock decorator handles exceptions"""
        from utils.phase_locking import with_phase_transition_lock
        
        # Mock lock
        mock_lock = MagicMock()
        mock_acquire.return_value = mock_lock
        
        # Create decorated function that raises exception
        @with_phase_transition_lock("feature_id")
        def test_function(feature_id: str):
            raise ValueError("Test error")
        
        # Call decorated function
        with pytest.raises(ValueError):
            test_function(feature_id="feature-123")
        
        # Verify lock was still released
        mock_release.assert_called_once_with(mock_lock)
