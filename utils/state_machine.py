"""
State Machine Service
Manages feature lifecycle, phase transitions, event recording, and idempotency
"""

import logging
import hashlib
import json
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List
from sqlalchemy.orm import Session
from sqlalchemy import text

from core.models import Feature, StateEvent, IdempotencyKey
from clients.redis_client import DistributedLock, get_redis
from errors.error_handler import (
    ValidationError,
    InternalServerError,
    ErrorCode,
    ConflictError,
)
from utils.phase_locking import PhaseLockManager

logger = logging.getLogger(__name__)

# Phase ordering
PHASE_ORDER = [1, 2, 3, 4, 5, 6, 7]
PHASE_NAMES = {
    1: "Requirements",
    2: "Architecture",
    3: "Implementation",
    4: "Test Generation",
    5: "CI/CD Pipelines",
    6: "Deployment",
    7: "Monitoring & Ops",
}

# Valid status values
VALID_STATUSES = {
    "initialized",
    "phase-1-in-progress",
    "phase-1-approved",
    "phase-2-in-progress",
    "phase-2-approved",
    "phase-3-in-progress",
    "phase-3-approved",
    "phase-4-in-progress",
    "phase-4-approved",
    "phase-5-in-progress",
    "phase-5-approved",
    "phase-6-in-progress",
    "phase-6-approved",
    "phase-7-in-progress",
    "phase-7-approved",
    "completed",
    "failed",
    "merge-failed",
}

# Valid event types
VALID_EVENT_TYPES = {
    "feature_created",
    "llm_generated",
    "pr_created",
    "pr_updated",
    "pr_closed",
    "approved",
    "rejected",
    "regenerated",
    "merged",
    "failed",
    "rollback",
    "phase_transition",
    "phase_completed",
}


class IdempotencyManager:
    """Manages idempotency key checking and storage"""

    @staticmethod
    def generate_key(
        webhook_source: str,
        event_type: str,
        feature_id: str,
        payload: Dict[str, Any],
    ) -> str:
        """
        Generate idempotency key from webhook details
        
        Args:
            webhook_source: Source of webhook (e.g., 'n8n', 'github')
            event_type: Type of event
            feature_id: Feature ID
            payload: Event payload
            
        Returns:
            SHA-256 hash as idempotency key
        """
        key_data = f"{webhook_source}:{event_type}:{feature_id}:{json.dumps(payload, sort_keys=True)}"
        return hashlib.sha256(key_data.encode()).hexdigest()

    @staticmethod
    def check_idempotency(
        db: Session,
        key: str,
        timeout_seconds: int = 30,
    ) -> Optional[Dict[str, Any]]:
        """
        Check if idempotency key has been processed
        
        Args:
            db: Database session
            key: Idempotency key
            timeout_seconds: Timeout for processing status (default 30s)
            
        Returns:
            Result data if completed, None if not found or still processing
            
        Raises:
            ConflictError: If key is still being processed (HTTP 202)
        """
        try:
            idempotency_record = db.query(IdempotencyKey).filter(
                IdempotencyKey.key == key
            ).first()

            if not idempotency_record:
                return None

            if idempotency_record.status == "completed":
                logger.info(f"Idempotency key already processed: {key}")
                return idempotency_record.result

            if idempotency_record.status == "processing":
                # Check if processing has timed out
                elapsed = (datetime.utcnow() - idempotency_record.created_at).total_seconds()
                if elapsed > timeout_seconds:
                    logger.warning(f"Processing timeout for idempotency key: {key}")
                    return None
                else:
                    # Still processing - return 202 Accepted
                    raise ConflictError(
                        message="Request is still being processed",
                        error_code=ErrorCode.CONFLICT,
                        status_code=202,
                    )

            return None

        except ConflictError:
            raise
        except Exception as e:
            logger.error(f"Failed to check idempotency: {e}")
            raise InternalServerError(
                message="Failed to check idempotency",
                error_code=ErrorCode.INTERNAL_SERVER_ERROR,
            )

    @staticmethod
    def create_idempotency_record(
        db: Session,
        key: str,
        ttl_days: int = 7,
    ) -> bool:
        """
        Create idempotency record with processing status
        
        Args:
            db: Database session
            key: Idempotency key
            ttl_days: Time-to-live in days (default 7)
            
        Returns:
            True if created, False if already exists
        """
        try:
            existing = db.query(IdempotencyKey).filter(
                IdempotencyKey.key == key
            ).first()

            if existing:
                logger.debug(f"Idempotency key already exists: {key}")
                return False

            idempotency_record = IdempotencyKey(
                key=key,
                status="processing",
                ttl_expires_at=datetime.utcnow() + timedelta(days=ttl_days),
            )

            db.add(idempotency_record)
            db.commit()

            logger.info(f"Idempotency record created: {key}")
            return True

        except Exception as e:
            logger.error(f"Failed to create idempotency record: {e}")
            db.rollback()
            raise InternalServerError(
                message="Failed to create idempotency record",
                error_code=ErrorCode.INTERNAL_SERVER_ERROR,
            )

    @staticmethod
    def mark_completed(
        db: Session,
        key: str,
        result: Optional[Dict[str, Any]] = None,
    ) -> bool:
        """
        Mark idempotency record as completed
        
        Args:
            db: Database session
            key: Idempotency key
            result: Result data to store
            
        Returns:
            True if marked completed, False if not found
        """
        try:
            idempotency_record = db.query(IdempotencyKey).filter(
                IdempotencyKey.key == key
            ).first()

            if not idempotency_record:
                logger.warning(f"Idempotency record not found: {key}")
                return False

            idempotency_record.status = "completed"
            idempotency_record.result = result or {}

            db.commit()

            logger.info(f"Idempotency record marked completed: {key}")
            return True

        except Exception as e:
            logger.error(f"Failed to mark idempotency completed: {e}")
            db.rollback()
            raise InternalServerError(
                message="Failed to mark idempotency completed",
                error_code=ErrorCode.INTERNAL_SERVER_ERROR,
            )


class StateEventRecorder:
    """Records state machine events for audit trail"""

    @staticmethod
    def record_event(
        db: Session,
        feature_id: str,
        phase: int,
        event_type: str,
        user_id: Optional[str] = None,
        payload: Optional[Dict[str, Any]] = None,
    ) -> StateEvent:
        """
        Record a state machine event
        
        Args:
            db: Database session
            feature_id: Feature ID
            phase: Phase number (1-7)
            event_type: Type of event
            user_id: User ID (optional)
            payload: Event-specific data (optional)
            
        Returns:
            Created StateEvent
            
        Raises:
            ValidationError: If event_type is invalid
            InternalServerError: If recording fails
        """
        try:
            # Validate event type
            if event_type not in VALID_EVENT_TYPES:
                raise ValidationError(
                    message=f"Invalid event type: {event_type}",
                    error_id=ErrorCode.VALIDATION_ERROR,
                )

            # Validate phase
            if phase < 1 or phase > 7:
                raise ValidationError(
                    message=f"Invalid phase: {phase}",
                    error_id=ErrorCode.VALIDATION_ERROR,
                )

            state_event = StateEvent(
                feature_id=feature_id,
                phase=phase,
                event_type=event_type,
                user_id=user_id,
                payload=payload or {},
                timestamp=datetime.utcnow(),
            )

            db.add(state_event)
            db.flush()  # Get the event_id

            logger.info(
                f"State event recorded: {state_event.event_id} "
                f"(feature: {feature_id}, phase: {phase}, type: {event_type})"
            )

            return state_event

        except ValidationError:
            raise
        except Exception as e:
            logger.error(f"Failed to record state event: {e}")
            raise InternalServerError(
                message="Failed to record state event",
                error_code=ErrorCode.INTERNAL_SERVER_ERROR,
            )

    @staticmethod
    def get_feature_events(
        db: Session,
        feature_id: str,
        phase: Optional[int] = None,
        event_type: Optional[str] = None,
        limit: int = 100,
    ) -> List[StateEvent]:
        """
        Retrieve state machine events for a feature
        
        Args:
            db: Database session
            feature_id: Feature ID
            phase: Optional phase filter
            event_type: Optional event type filter
            limit: Maximum number of events to return
            
        Returns:
            List of StateEvent records
        """
        try:
            query = db.query(StateEvent).filter(
                StateEvent.feature_id == feature_id
            )

            if phase is not None:
                query = query.filter(StateEvent.phase == phase)

            if event_type is not None:
                query = query.filter(StateEvent.event_type == event_type)

            events = query.order_by(StateEvent.timestamp.desc()).limit(limit).all()

            logger.debug(f"Retrieved {len(events)} events for feature {feature_id}")
            return events

        except Exception as e:
            logger.error(f"Failed to retrieve state events: {e}")
            raise InternalServerError(
                message="Failed to retrieve state events",
                error_code=ErrorCode.INTERNAL_SERVER_ERROR,
            )


class PhaseTransitionManager:
    """Manages phase transitions with locking and validation"""

    @staticmethod
    def can_transition_to_next_phase(
        db: Session,
        feature: Feature,
    ) -> bool:
        """
        Check if feature can transition to next phase
        
        Args:
            db: Database session
            feature: Feature to check
            
        Returns:
            True if transition is allowed, False otherwise
        """
        try:
            # Check if current phase is approved
            expected_status = f"phase-{feature.current_phase}-approved"
            if feature.status != expected_status:
                logger.debug(
                    f"Feature {feature.feature_id} cannot transition: "
                    f"status is {feature.status}, expected {expected_status}"
                )
                return False

            # Check if next phase exists
            if feature.current_phase >= 7:
                logger.debug(f"Feature {feature.feature_id} is already at final phase")
                return False

            return True

        except Exception as e:
            logger.error(f"Failed to check phase transition: {e}")
            return False

    @staticmethod
    def transition_to_next_phase(
        db: Session,
        feature: Feature,
        user_id: Optional[str] = None,
    ) -> bool:
        """
        Transition feature to next phase with distributed lock
        
        Args:
            db: Database session
            feature: Feature to transition
            user_id: User ID triggering transition (optional)
            
        Returns:
            True if transition succeeded, False otherwise
            
        Raises:
            ValidationError: If transition is not allowed
            ConflictError: If phase transition is already in progress
            InternalServerError: If transition fails
        """
        # Acquire distributed lock for phase transition
        # This prevents race conditions when multiple requests try to transition simultaneously
        lock = PhaseLockManager.acquire_phase_transition_lock(
            feature.feature_id,
            timeout=30,
            wait_timeout=5,
        )

        try:
            # Check if transition is allowed
            if not PhaseTransitionManager.can_transition_to_next_phase(db, feature):
                raise ValidationError(
                    message="Feature cannot transition to next phase",
                    error_id=ErrorCode.VALIDATION_ERROR,
                )

            # Use SERIALIZABLE transaction for atomicity
            db.execute(text("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE"))

            # Update feature
            next_phase = feature.current_phase + 1
            feature.current_phase = next_phase
            feature.status = f"phase-{next_phase}-in-progress"
            feature.updated_at = datetime.utcnow()

            db.flush()

            # Record transition event
            StateEventRecorder.record_event(
                db=db,
                feature_id=feature.feature_id,
                phase=next_phase,
                event_type="phase_transition",
                user_id=user_id,
                payload={
                    "from_phase": next_phase - 1,
                    "to_phase": next_phase,
                    "phase_name": PHASE_NAMES.get(next_phase, "Unknown"),
                },
            )

            db.commit()

            logger.info(
                f"Feature {feature.feature_id} transitioned to phase {next_phase}"
            )
            return True

        except (ValidationError, ConflictError):
            db.rollback()
            raise
        except Exception as e:
            logger.error(f"Failed to transition phase: {e}")
            db.rollback()
            raise InternalServerError(
                message="Failed to transition phase",
                error_code=ErrorCode.INTERNAL_SERVER_ERROR,
            )
        finally:
            # Always release the lock
            PhaseLockManager.release_lock(lock)

    @staticmethod
    def approve_phase(
        db: Session,
        feature: Feature,
        user_id: Optional[str] = None,
    ) -> bool:
        """
        Approve current phase with distributed lock
        
        Args:
            db: Database session
            feature: Feature to approve
            user_id: User ID approving (optional)
            
        Returns:
            True if approval succeeded, False otherwise
            
        Raises:
            ValidationError: If approval is not allowed
            ConflictError: If phase approval is already in progress (prevents duplicate approvals)
            InternalServerError: If approval fails
        """
        # Acquire distributed lock for phase approval
        # This prevents duplicate approvals when multiple requests arrive simultaneously
        lock = PhaseLockManager.acquire_phase_approval_lock(
            feature.feature_id,
            feature.current_phase,
            timeout=30,
            wait_timeout=5,
        )

        try:
            # Check if phase is in progress
            expected_status = f"phase-{feature.current_phase}-in-progress"
            if feature.status != expected_status:
                raise ValidationError(
                    message=f"Phase cannot be approved. Current status: {feature.status}",
                )

            # Use SERIALIZABLE transaction for atomicity
            db.execute(text("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE"))

            # Update feature status
            feature.status = f"phase-{feature.current_phase}-approved"
            feature.updated_at = datetime.utcnow()

            db.flush()

            # Record approval event
            StateEventRecorder.record_event(
                db=db,
                feature_id=feature.feature_id,
                phase=feature.current_phase,
                event_type="approved",
                user_id=user_id,
                payload={
                    "phase": feature.current_phase,
                    "phase_name": PHASE_NAMES.get(feature.current_phase, "Unknown"),
                },
            )

            db.commit()

            logger.info(
                f"Phase {feature.current_phase} approved for feature {feature.feature_id}"
            )
            return True

        except (ValidationError, ConflictError):
            db.rollback()
            raise
        except Exception as e:
            logger.error(f"Failed to approve phase: {e}")
            db.rollback()
            raise InternalServerError(
                message="Failed to approve phase",
                error_code=ErrorCode.INTERNAL_SERVER_ERROR,
            )
        finally:
            # Always release the lock
            PhaseLockManager.release_lock(lock)

    @staticmethod
    def reject_phase(
        db: Session,
        feature: Feature,
        reason: str,
        user_id: Optional[str] = None,
    ) -> bool:
        """
        Reject current phase and request changes
        
        Args:
            db: Database session
            feature: Feature to reject
            reason: Reason for rejection
            user_id: User ID rejecting (optional)
            
        Returns:
            True if rejection succeeded, False otherwise
            
        Raises:
            ValidationError: If rejection is not allowed
            InternalServerError: If rejection fails
        """
        try:
            # Check if phase is in progress
            expected_status = f"phase-{feature.current_phase}-in-progress"
            if feature.status != expected_status:
                raise ValidationError(
                    message=f"Phase cannot be rejected. Current status: {feature.status}",
                )

            # Use SERIALIZABLE transaction for atomicity
            db.execute(text("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE"))

            # Keep status as in-progress (don't approve)
            feature.updated_at = datetime.utcnow()

            db.flush()

            # Record rejection event
            StateEventRecorder.record_event(
                db=db,
                feature_id=feature.feature_id,
                phase=feature.current_phase,
                event_type="rejected",
                user_id=user_id,
                payload={
                    "phase": feature.current_phase,
                    "phase_name": PHASE_NAMES.get(feature.current_phase, "Unknown"),
                    "reason": reason,
                },
            )

            db.commit()

            logger.info(
                f"Phase {feature.current_phase} rejected for feature {feature.feature_id}: {reason}"
            )
            return True

        except ValidationError:
            db.rollback()
            raise
        except Exception as e:
            logger.error(f"Failed to reject phase: {e}")
            db.rollback()
            raise InternalServerError(
                message="Failed to reject phase",
                error_code=ErrorCode.INTERNAL_SERVER_ERROR,
            )
