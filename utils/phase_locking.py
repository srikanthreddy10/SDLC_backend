"""
Phase Transition Locking Service
Implements Redis-based distributed locks for phase transitions
Prevents race conditions and ensures atomic phase transitions
"""

import logging
import time
from typing import Optional, Callable, Any
from functools import wraps
from datetime import datetime, timedelta

from clients.redis_client import DistributedLock, get_redis
from errors.error_handler import ConflictError, ErrorCode

logger = logging.getLogger(__name__)


class PhaseLockManager:
    """
    Manages distributed locks for phase transitions
    Ensures only one phase transition occurs at a time per feature
    """

    # Lock timeout in seconds (default 30s, configurable)
    DEFAULT_LOCK_TIMEOUT = 30
    
    # Lock acquisition timeout in seconds (how long to wait for lock)
    LOCK_ACQUISITION_TIMEOUT = 5

    @staticmethod
    def get_phase_transition_lock(
        feature_id: str,
        timeout: int = DEFAULT_LOCK_TIMEOUT,
    ) -> DistributedLock:
        """
        Get a distributed lock for phase transition
        
        Args:
            feature_id: Feature ID
            timeout: Lock timeout in seconds (default 30)
            
        Returns:
            DistributedLock instance
        """
        lock_key = f"feature:{feature_id}:phase-transition"
        return DistributedLock(lock_key, timeout=timeout)

    @staticmethod
    def get_phase_approval_lock(
        feature_id: str,
        phase: int,
        timeout: int = DEFAULT_LOCK_TIMEOUT,
    ) -> DistributedLock:
        """
        Get a distributed lock for phase approval
        Prevents duplicate approvals of the same phase
        
        Args:
            feature_id: Feature ID
            phase: Phase number
            timeout: Lock timeout in seconds (default 30)
            
        Returns:
            DistributedLock instance
        """
        lock_key = f"feature:{feature_id}:phase-{phase}:approval"
        return DistributedLock(lock_key, timeout=timeout)

    @staticmethod
    def acquire_phase_transition_lock(
        feature_id: str,
        timeout: int = DEFAULT_LOCK_TIMEOUT,
        wait_timeout: int = LOCK_ACQUISITION_TIMEOUT,
    ) -> DistributedLock:
        """
        Acquire a phase transition lock with retry logic
        
        Args:
            feature_id: Feature ID
            timeout: Lock timeout in seconds
            wait_timeout: How long to wait for lock acquisition
            
        Returns:
            Acquired DistributedLock instance
            
        Raises:
            ConflictError: If lock cannot be acquired within wait_timeout
        """
        lock = PhaseLockManager.get_phase_transition_lock(feature_id, timeout)
        
        start_time = time.time()
        while time.time() - start_time < wait_timeout:
            if lock.acquire():
                logger.info(f"Phase transition lock acquired for feature {feature_id}")
                return lock
            
            # Wait a bit before retrying
            time.sleep(0.1)
        
        # Lock acquisition timed out
        logger.warning(
            f"Failed to acquire phase transition lock for feature {feature_id} "
            f"within {wait_timeout}s"
        )
        raise ConflictError(
            message="Phase transition already in progress. Please try again later.",
            error_code=ErrorCode.CONFLICT,
        )

    @staticmethod
    def acquire_phase_approval_lock(
        feature_id: str,
        phase: int,
        timeout: int = DEFAULT_LOCK_TIMEOUT,
        wait_timeout: int = LOCK_ACQUISITION_TIMEOUT,
    ) -> DistributedLock:
        """
        Acquire a phase approval lock with retry logic
        Prevents duplicate approvals
        
        Args:
            feature_id: Feature ID
            phase: Phase number
            timeout: Lock timeout in seconds
            wait_timeout: How long to wait for lock acquisition
            
        Returns:
            Acquired DistributedLock instance
            
        Raises:
            ConflictError: If lock cannot be acquired within wait_timeout
        """
        lock = PhaseLockManager.get_phase_approval_lock(feature_id, phase, timeout)
        
        start_time = time.time()
        while time.time() - start_time < wait_timeout:
            if lock.acquire():
                logger.info(
                    f"Phase approval lock acquired for feature {feature_id}, phase {phase}"
                )
                return lock
            
            # Wait a bit before retrying
            time.sleep(0.1)
        
        # Lock acquisition timed out
        logger.warning(
            f"Failed to acquire phase approval lock for feature {feature_id}, phase {phase} "
            f"within {wait_timeout}s"
        )
        raise ConflictError(
            message="Phase approval already in progress. Please try again later.",
            error_code=ErrorCode.CONFLICT,
        )

    @staticmethod
    def check_lock_status(
        feature_id: str,
        phase: Optional[int] = None,
    ) -> dict:
        """
        Check if a lock is currently held
        
        Args:
            feature_id: Feature ID
            phase: Phase number (optional, for approval lock)
            
        Returns:
            Dictionary with lock status information
        """
        redis_client = get_redis()
        
        if phase is not None:
            # Check approval lock
            lock_key = f"lock:feature:{feature_id}:phase-{phase}:approval"
        else:
            # Check transition lock
            lock_key = f"lock:feature:{feature_id}:phase-transition"
        
        try:
            lock_value = redis_client.get(lock_key)
            ttl = redis_client.ttl(lock_key)
            
            return {
                "locked": lock_value is not None,
                "lock_key": lock_key,
                "ttl_seconds": ttl if ttl > 0 else None,
                "timestamp": datetime.utcnow().isoformat(),
            }
        except Exception as e:
            logger.error(f"Failed to check lock status: {e}")
            return {
                "locked": False,
                "lock_key": lock_key,
                "error": str(e),
                "timestamp": datetime.utcnow().isoformat(),
            }

    @staticmethod
    def release_lock(lock: DistributedLock) -> bool:
        """
        Release a distributed lock
        
        Args:
            lock: DistributedLock instance to release
            
        Returns:
            True if lock was released, False otherwise
        """
        try:
            result = lock.release()
            if result:
                logger.info(f"Lock released: {lock.key}")
            return result
        except Exception as e:
            logger.error(f"Failed to release lock: {e}")
            return False

    @staticmethod
    def extend_lock(
        lock: DistributedLock,
        additional_timeout: int = 10,
    ) -> bool:
        """
        Extend a lock's timeout
        Useful for long-running operations
        
        Args:
            lock: DistributedLock instance
            additional_timeout: Additional timeout in seconds
            
        Returns:
            True if lock was extended, False otherwise
        """
        try:
            result = lock.extend(additional_timeout)
            if result:
                logger.info(f"Lock extended: {lock.key} (+{additional_timeout}s)")
            return result
        except Exception as e:
            logger.error(f"Failed to extend lock: {e}")
            return False


def with_phase_transition_lock(
    feature_id_param: str = "feature_id",
    timeout: int = PhaseLockManager.DEFAULT_LOCK_TIMEOUT,
):
    """
    Decorator for functions that perform phase transitions
    Automatically acquires and releases phase transition lock
    
    Args:
        feature_id_param: Name of the parameter containing feature_id
        timeout: Lock timeout in seconds
        
    Usage:
        @with_phase_transition_lock("feature_id")
        def transition_phase(feature_id: str, ...):
            # Phase transition logic
            pass
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs) -> Any:
            # Extract feature_id from kwargs or args
            feature_id = kwargs.get(feature_id_param)
            
            if not feature_id:
                # Try to find it in args by parameter name
                import inspect
                sig = inspect.signature(func)
                params = list(sig.parameters.keys())
                if feature_id_param in params:
                    idx = params.index(feature_id_param)
                    if idx < len(args):
                        feature_id = args[idx]
            
            if not feature_id:
                raise ValueError(f"Could not find {feature_id_param} in function arguments")
            
            # Acquire lock
            lock = PhaseLockManager.acquire_phase_transition_lock(feature_id, timeout)
            
            try:
                # Execute function
                result = func(*args, **kwargs)
                return result
            finally:
                # Release lock
                PhaseLockManager.release_lock(lock)
        
        return wrapper
    return decorator


def with_phase_approval_lock(
    feature_id_param: str = "feature_id",
    phase_param: str = "phase",
    timeout: int = PhaseLockManager.DEFAULT_LOCK_TIMEOUT,
):
    """
    Decorator for functions that approve phases
    Automatically acquires and releases phase approval lock
    Prevents duplicate approvals
    
    Args:
        feature_id_param: Name of the parameter containing feature_id
        phase_param: Name of the parameter containing phase number
        timeout: Lock timeout in seconds
        
    Usage:
        @with_phase_approval_lock("feature_id", "phase")
        def approve_phase(feature_id: str, phase: int, ...):
            # Phase approval logic
            pass
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs) -> Any:
            # Extract feature_id and phase from kwargs or args
            feature_id = kwargs.get(feature_id_param)
            phase = kwargs.get(phase_param)
            
            if not feature_id or phase is None:
                # Try to find them in args by parameter name
                import inspect
                sig = inspect.signature(func)
                params = list(sig.parameters.keys())
                
                if not feature_id and feature_id_param in params:
                    idx = params.index(feature_id_param)
                    if idx < len(args):
                        feature_id = args[idx]
                
                if phase is None and phase_param in params:
                    idx = params.index(phase_param)
                    if idx < len(args):
                        phase = args[idx]
            
            if not feature_id or phase is None:
                raise ValueError(
                    f"Could not find {feature_id_param} or {phase_param} in function arguments"
                )
            
            # Acquire lock
            lock = PhaseLockManager.acquire_phase_approval_lock(
                feature_id, phase, timeout
            )
            
            try:
                # Execute function
                result = func(*args, **kwargs)
                return result
            finally:
                # Release lock
                PhaseLockManager.release_lock(lock)
        
        return wrapper
    return decorator
