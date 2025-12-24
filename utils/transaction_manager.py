"""
Transaction Management and Rollback Handler
Implements PostgreSQL transaction rollback, consistency checks, and state recovery
"""

import logging
import json
from contextlib import contextmanager
from datetime import datetime
from typing import Optional, Dict, Any, Callable, List
from sqlalchemy.orm import Session
from sqlalchemy import text, event
from sqlalchemy.exc import SQLAlchemyError, IntegrityError

from errors.error_handler import (
    InternalServerError,
    ErrorCode,
    APIError,
)

logger = logging.getLogger(__name__)


class TransactionContext:
    """Context manager for database transactions with automatic rollback"""

    def __init__(
        self,
        db: Session,
        isolation_level: str = "SERIALIZABLE",
        savepoint_name: Optional[str] = None,
    ):
        """
        Initialize transaction context.

        Args:
            db: SQLAlchemy session
            isolation_level: Transaction isolation level (default: SERIALIZABLE)
            savepoint_name: Optional savepoint name for nested transactions
        """
        self.db = db
        self.isolation_level = isolation_level
        self.savepoint_name = savepoint_name
        self.is_committed = False
        self.is_rolled_back = False
        self.rollback_handlers: List[Callable] = []

    def add_rollback_handler(self, handler: Callable) -> None:
        """
        Register a handler to execute on rollback.

        Args:
            handler: Callable to execute on rollback
        """
        self.rollback_handlers.append(handler)

    def __enter__(self) -> "TransactionContext":
        """Enter transaction context"""
        try:
            # Determine database type (try multiple ways to get URL)
            is_postgresql = False
            try:
                if hasattr(self.db.bind, 'url'):
                    is_postgresql = "postgresql" in str(self.db.bind.url)
                elif hasattr(self.db, 'get_bind'):
                    bind = self.db.get_bind()
                    if hasattr(bind, 'url'):
                        is_postgresql = "postgresql" in str(bind.url)
            except Exception:
                # If we can't determine, assume SQLite (safer)
                is_postgresql = False
            
            # Set isolation level (PostgreSQL only - SQLite doesn't support this)
            if self.isolation_level and is_postgresql:
                self.db.execute(
                    text(f"SET TRANSACTION ISOLATION LEVEL {self.isolation_level}")
                )

            # Create savepoint if nested (PostgreSQL only)
            if self.savepoint_name and is_postgresql:
                self.db.execute(text(f"SAVEPOINT {self.savepoint_name}"))

            logger.debug(
                f"Transaction started (isolation: {self.isolation_level})",
                extra={"savepoint": self.savepoint_name},
            )

            return self

        except Exception as e:
            logger.error(f"Failed to start transaction: {e}")
            raise InternalServerError(
                message="Failed to start transaction",
                error_code=ErrorCode.DATABASE_ERROR,
            )

    def __exit__(self, exc_type, exc_val, exc_tb) -> bool:
        """Exit transaction context with automatic rollback on error"""
        if exc_type is not None:
            # Error occurred - rollback
            self._rollback(exc_type, exc_val, exc_tb)
            return False  # Re-raise the exception

        if not self.is_committed:
            # No explicit commit - auto-commit
            self.commit()

        return True

    def commit(self) -> None:
        """Commit transaction"""
        if self.is_committed or self.is_rolled_back:
            logger.warning("Transaction already finalized")
            return

        try:
            self.db.commit()
            self.is_committed = True

            logger.debug(
                "Transaction committed",
                extra={"savepoint": self.savepoint_name},
            )

        except Exception as e:
            logger.error(f"Failed to commit transaction: {e}")
            self._rollback(type(e), e, None)
            raise InternalServerError(
                message="Failed to commit transaction",
                error_code=ErrorCode.TRANSACTION_FAILED,
            )

    def _rollback(
        self,
        exc_type: type,
        exc_val: Exception,
        exc_tb: Any,
    ) -> None:
        """
        Rollback transaction and execute handlers.

        Args:
            exc_type: Exception type
            exc_val: Exception value
            exc_tb: Exception traceback
        """
        if self.is_rolled_back:
            return

        try:
            # Execute rollback handlers
            for handler in self.rollback_handlers:
                try:
                    handler()
                except Exception as handler_error:
                    logger.error(
                        f"Rollback handler failed: {handler_error}",
                        exc_info=True,
                    )

            # Determine database type (try multiple ways to get URL)
            is_postgresql = False
            try:
                if hasattr(self.db.bind, 'url'):
                    is_postgresql = "postgresql" in str(self.db.bind.url)
                elif hasattr(self.db, 'get_bind'):
                    bind = self.db.get_bind()
                    if hasattr(bind, 'url'):
                        is_postgresql = "postgresql" in str(bind.url)
            except Exception:
                # If we can't determine, assume SQLite (safer)
                is_postgresql = False
            
            # Rollback transaction
            if self.savepoint_name and is_postgresql:
                self.db.execute(text(f"ROLLBACK TO SAVEPOINT {self.savepoint_name}"))
            else:
                self.db.rollback()

            self.is_rolled_back = True

            logger.warning(
                f"Transaction rolled back due to {exc_type.__name__}: {str(exc_val)}",
                extra={
                    "exception_type": exc_type.__name__,
                    "exception_message": str(exc_val),
                    "savepoint": self.savepoint_name,
                },
                exc_info=(exc_type, exc_val, exc_tb),
            )

        except Exception as rollback_error:
            logger.error(
                f"Failed to rollback transaction: {rollback_error}",
                exc_info=True,
            )


@contextmanager
def transaction_context(
    db: Session,
    isolation_level: str = "SERIALIZABLE",
    savepoint_name: Optional[str] = None,
):
    """
    Context manager for database transactions.

    Usage:
        with transaction_context(db) as tx:
            # Perform operations
            tx.commit()

    Args:
        db: SQLAlchemy session
        isolation_level: Transaction isolation level
        savepoint_name: Optional savepoint name

    Yields:
        TransactionContext instance
    """
    ctx = TransactionContext(db, isolation_level, savepoint_name)
    try:
        yield ctx
    except Exception as e:
        if not ctx.is_rolled_back:
            ctx._rollback(type(e), e, None)
        raise
    finally:
        if not ctx.is_committed and not ctx.is_rolled_back:
            ctx._rollback(Exception, Exception("Context exit"), None)


class ConsistencyChecker:
    """Validates data consistency after operations"""

    @staticmethod
    def check_feature_consistency(
        db: Session,
        feature_id: str,
    ) -> Dict[str, Any]:
        """
        Check feature data consistency.

        Args:
            db: Database session
            feature_id: Feature ID to check

        Returns:
            Dictionary with consistency check results

        Raises:
            InternalServerError: If consistency check fails
        """
        try:
            from models import Feature, StateEvent, ArtifactVersion

            feature = db.query(Feature).filter(
                Feature.feature_id == feature_id
            ).first()

            if not feature:
                return {
                    "is_consistent": False,
                    "errors": ["Feature not found"],
                }

            errors = []

            # Check phase is valid
            if feature.current_phase < 1 or feature.current_phase > 7:
                errors.append(
                    f"Invalid phase: {feature.current_phase} (must be 1-7)"
                )

            # Check status matches phase
            expected_status_prefix = f"phase-{feature.current_phase}"
            if not feature.status.startswith(expected_status_prefix) and feature.status not in [
                "initialized",
                "completed",
                "failed",
            ]:
                errors.append(
                    f"Status '{feature.status}' does not match phase {feature.current_phase}"
                )

            # Check state events exist for current phase
            state_events = db.query(StateEvent).filter(
                StateEvent.feature_id == feature_id,
                StateEvent.phase == feature.current_phase,
            ).all()

            if not state_events and feature.status != "initialized":
                errors.append(
                    f"No state events found for phase {feature.current_phase}"
                )

            # Check artifact versions exist for completed phases
            for phase in range(1, feature.current_phase):
                artifact = db.query(ArtifactVersion).filter(
                    ArtifactVersion.feature_id == feature_id,
                    ArtifactVersion.phase == phase,
                ).first()

                if not artifact:
                    errors.append(f"No artifact found for phase {phase}")

            is_consistent = len(errors) == 0

            logger.info(
                f"Consistency check for feature {feature_id}: {'PASS' if is_consistent else 'FAIL'}",
                extra={
                    "feature_id": feature_id,
                    "is_consistent": is_consistent,
                    "error_count": len(errors),
                },
            )

            return {
                "is_consistent": is_consistent,
                "errors": errors,
                "feature_id": feature_id,
                "current_phase": feature.current_phase,
                "status": feature.status,
            }

        except Exception as e:
            logger.error(f"Consistency check failed: {e}")
            raise InternalServerError(
                message="Consistency check failed",
                error_code=ErrorCode.DATABASE_ERROR,
            )

    @staticmethod
    def check_idempotency_key_consistency(
        db: Session,
        feature_id: str,
    ) -> Dict[str, Any]:
        """
        Check idempotency key consistency for feature.

        Args:
            db: Database session
            feature_id: Feature ID to check

        Returns:
            Dictionary with consistency check results
        """
        try:
            from models import IdempotencyKey

            orphaned_keys = db.query(IdempotencyKey).filter(
                IdempotencyKey.key.like(f"%{feature_id}%"),
                IdempotencyKey.status == "processing",
            ).all()

            errors = []
            if orphaned_keys:
                errors.append(
                    f"Found {len(orphaned_keys)} orphaned idempotency keys in 'processing' state"
                )

            is_consistent = len(errors) == 0

            logger.info(
                f"Idempotency key consistency check for feature {feature_id}: "
                f"{'PASS' if is_consistent else 'FAIL'}",
                extra={
                    "feature_id": feature_id,
                    "is_consistent": is_consistent,
                    "orphaned_keys": len(orphaned_keys),
                },
            )

            return {
                "is_consistent": is_consistent,
                "errors": errors,
                "orphaned_keys": len(orphaned_keys),
            }

        except Exception as e:
            logger.error(f"Idempotency key consistency check failed: {e}")
            raise InternalServerError(
                message="Idempotency key consistency check failed",
                error_code=ErrorCode.DATABASE_ERROR,
            )


class StateRecoveryManager:
    """Manages state recovery after failures"""

    @staticmethod
    def recover_feature_state(
        db: Session,
        feature_id: str,
    ) -> Dict[str, Any]:
        """
        Recover feature state to last known good state.

        Args:
            db: Database session
            feature_id: Feature ID to recover

        Returns:
            Dictionary with recovery results

        Raises:
            InternalServerError: If recovery fails
        """
        try:
            from models import Feature, StateEvent

            feature = db.query(Feature).filter(
                Feature.feature_id == feature_id
            ).first()

            if not feature:
                raise InternalServerError(
                    message=f"Feature {feature_id} not found",
                    error_code=ErrorCode.RESOURCE_NOT_FOUND,
                )

            # Get last successful event
            last_successful_event = (
                db.query(StateEvent)
                .filter(
                    StateEvent.feature_id == feature_id,
                    StateEvent.event_type.in_(["approved", "phase_completed"]),
                )
                .order_by(StateEvent.timestamp.desc())
                .first()
            )

            if not last_successful_event:
                logger.warning(
                    f"No successful events found for feature {feature_id}, "
                    "resetting to initialized state"
                )
                feature.status = "initialized"
                feature.current_phase = 1
            else:
                # Recover to last successful phase
                feature.current_phase = last_successful_event.phase
                feature.status = f"phase-{last_successful_event.phase}-approved"

            feature.updated_at = datetime.utcnow()

            db.commit()

            logger.info(
                f"Feature {feature_id} recovered to phase {feature.current_phase}",
                extra={
                    "feature_id": feature_id,
                    "recovered_phase": feature.current_phase,
                    "recovered_status": feature.status,
                },
            )

            return {
                "feature_id": feature_id,
                "recovered_phase": feature.current_phase,
                "recovered_status": feature.status,
                "last_successful_event": (
                    {
                        "event_id": last_successful_event.event_id,
                        "event_type": last_successful_event.event_type,
                        "timestamp": last_successful_event.timestamp.isoformat(),
                    }
                    if last_successful_event
                    else None
                ),
            }

        except APIError:
            raise
        except Exception as e:
            logger.error(f"State recovery failed: {e}")
            db.rollback()
            raise InternalServerError(
                message="State recovery failed",
                error_code=ErrorCode.DATABASE_ERROR,
            )

    @staticmethod
    def cleanup_orphaned_idempotency_keys(
        db: Session,
        feature_id: str,
    ) -> Dict[str, Any]:
        """
        Clean up orphaned idempotency keys for feature.

        Args:
            db: Database session
            feature_id: Feature ID

        Returns:
            Dictionary with cleanup results

        Raises:
            InternalServerError: If cleanup fails
        """
        try:
            from models import IdempotencyKey

            # Find orphaned keys (processing status for > 5 minutes)
            orphaned_keys = db.query(IdempotencyKey).filter(
                IdempotencyKey.key.like(f"%{feature_id}%"),
                IdempotencyKey.status == "processing",
            ).all()

            cleaned_count = 0
            for key_record in orphaned_keys:
                # Check if processing has timed out (> 5 minutes)
                elapsed = (
                    datetime.utcnow() - key_record.created_at
                ).total_seconds()
                if elapsed > 300:  # 5 minutes
                    db.delete(key_record)
                    cleaned_count += 1

            db.commit()

            logger.info(
                f"Cleaned up {cleaned_count} orphaned idempotency keys for feature {feature_id}",
                extra={
                    "feature_id": feature_id,
                    "cleaned_count": cleaned_count,
                },
            )

            return {
                "feature_id": feature_id,
                "cleaned_count": cleaned_count,
                "total_orphaned": len(orphaned_keys),
            }

        except Exception as e:
            logger.error(f"Idempotency key cleanup failed: {e}")
            db.rollback()
            raise InternalServerError(
                message="Idempotency key cleanup failed",
                error_code=ErrorCode.DATABASE_ERROR,
            )


class TransactionRollbackHandler:
    """Handles transaction rollback scenarios"""

    @staticmethod
    def handle_llm_call_failure(
        db: Session,
        feature_id: str,
        phase: int,
        error_message: str,
    ) -> None:
        """
        Handle LLM call failure with rollback.

        Args:
            db: Database session
            feature_id: Feature ID
            phase: Phase number
            error_message: Error message
        """
        try:
            from models import Feature, StateEvent

            # Record failure event
            state_event = StateEvent(
                feature_id=feature_id,
                phase=phase,
                event_type="failed",
                payload={
                    "error_type": "llm_call_failure",
                    "error_message": error_message,
                    "timestamp": datetime.utcnow().isoformat(),
                },
                timestamp=datetime.utcnow(),
            )

            db.add(state_event)

            # Update feature status to failed
            feature = db.query(Feature).filter(
                Feature.feature_id == feature_id
            ).first()

            if feature:
                feature.status = "failed"
                feature.updated_at = datetime.utcnow()

            db.commit()

            logger.error(
                f"LLM call failure handled for feature {feature_id}, phase {phase}",
                extra={
                    "feature_id": feature_id,
                    "phase": phase,
                    "error_message": error_message,
                },
            )

        except Exception as e:
            logger.error(f"Failed to handle LLM call failure: {e}")
            db.rollback()

    @staticmethod
    def handle_github_operation_failure(
        db: Session,
        feature_id: str,
        phase: int,
        operation: str,
        error_message: str,
    ) -> None:
        """
        Handle GitHub operation failure with rollback.

        Args:
            db: Database session
            feature_id: Feature ID
            phase: Phase number
            operation: GitHub operation (e.g., 'pr_creation', 'pr_merge')
            error_message: Error message
        """
        try:
            from models import Feature, StateEvent

            # Record failure event
            state_event = StateEvent(
                feature_id=feature_id,
                phase=phase,
                event_type="failed",
                payload={
                    "error_type": "github_operation_failure",
                    "operation": operation,
                    "error_message": error_message,
                    "timestamp": datetime.utcnow().isoformat(),
                },
                timestamp=datetime.utcnow(),
            )

            db.add(state_event)

            # Update feature status to failed
            feature = db.query(Feature).filter(
                Feature.feature_id == feature_id
            ).first()

            if feature:
                feature.status = "failed"
                feature.updated_at = datetime.utcnow()

            db.commit()

            logger.error(
                f"GitHub operation failure handled for feature {feature_id}, "
                f"phase {phase}, operation {operation}",
                extra={
                    "feature_id": feature_id,
                    "phase": phase,
                    "operation": operation,
                    "error_message": error_message,
                },
            )

        except Exception as e:
            logger.error(f"Failed to handle GitHub operation failure: {e}")
            db.rollback()

    @staticmethod
    def handle_database_failure(
        db: Session,
        feature_id: str,
        phase: int,
        error_message: str,
    ) -> None:
        """
        Handle database operation failure with rollback.

        Args:
            db: Database session
            feature_id: Feature ID
            phase: Phase number
            error_message: Error message
        """
        try:
            db.rollback()

            logger.error(
                f"Database failure handled for feature {feature_id}, phase {phase}",
                extra={
                    "feature_id": feature_id,
                    "phase": phase,
                    "error_message": error_message,
                },
            )

        except Exception as e:
            logger.error(f"Failed to handle database failure: {e}")
