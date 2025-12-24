"""
Tests for Transaction Manager and Rollback Handler
Tests transaction rollback, consistency checks, and state recovery
"""

import pytest
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from sqlalchemy import text

from transaction_manager import (
    TransactionContext,
    transaction_context,
    ConsistencyChecker,
    StateRecoveryManager,
    TransactionRollbackHandler,
)
from models import Feature, StateEvent, IdempotencyKey, ArtifactVersion
from error_handler import InternalServerError, ErrorCode


@pytest.fixture
def sample_feature(db: Session) -> Feature:
    """Create a sample feature for testing"""
    feature = Feature(
        feature_id="test-feature-001",
        name="Test Feature",
        description="A test feature",
        owner_id="user-123",
        current_phase=1,
        status="phase-1-in-progress",
    )
    db.add(feature)
    db.commit()
    return feature


@pytest.fixture
def sample_feature_with_events(db: Session, sample_feature: Feature) -> Feature:
    """Create a feature with state events"""
    # Add state events
    for phase in range(1, 4):
        event = StateEvent(
            feature_id=sample_feature.feature_id,
            phase=phase,
            event_type="phase_completed" if phase < 3 else "phase_transition",
            payload={"phase": phase},
            timestamp=datetime.utcnow(),
        )
        db.add(event)

    db.commit()
    return sample_feature


class TestTransactionContext:
    """Tests for TransactionContext"""

    def test_transaction_commit_success(self, db: Session, sample_feature: Feature):
        """Test successful transaction commit"""
        ctx = TransactionContext(db)
        with ctx:
            sample_feature.status = "phase-1-approved"
            db.add(sample_feature)
            ctx.commit()

        # Verify commit
        db.refresh(sample_feature)
        assert sample_feature.status == "phase-1-approved"

    def test_transaction_rollback_handler_execution(self, db: Session):
        """Test rollback handler execution"""
        handler_called = []

        def test_handler():
            handler_called.append(True)

        ctx = TransactionContext(db)
        ctx.add_rollback_handler(test_handler)
        
        try:
            with ctx:
                raise ValueError("Test error")
        except ValueError:
            pass

        assert len(handler_called) == 1

    def test_transaction_isolation_level(self, db: Session, sample_feature: Feature):
        """Test transaction isolation level setting"""
        ctx = TransactionContext(db, isolation_level="SERIALIZABLE")
        with ctx:
            sample_feature.status = "phase-1-approved"
            db.add(sample_feature)
            ctx.commit()
        
        db.refresh(sample_feature)
        assert sample_feature.status == "phase-1-approved"

    def test_transaction_double_commit_prevention(self, db: Session):
        """Test prevention of double commit"""
        ctx = TransactionContext(db)
        with ctx:
            ctx.commit()
            # Second commit should be ignored
            ctx.commit()

    def test_transaction_context_auto_commit(self, db: Session, sample_feature: Feature):
        """Test automatic commit on context exit"""
        feature_id = sample_feature.feature_id
        
        ctx = TransactionContext(db)
        with ctx:
            sample_feature.status = "phase-1-approved"
            db.add(sample_feature)
            # No explicit commit - should auto-commit

        # Verify auto-commit by querying fresh from database
        db.expunge_all()
        refreshed_feature = db.query(Feature).filter(
            Feature.feature_id == feature_id
        ).first()
        assert refreshed_feature.status == "phase-1-approved"


class TestConsistencyChecker:
    """Tests for ConsistencyChecker"""

    def test_check_feature_consistency_valid(
        self, db: Session, sample_feature_with_events: Feature
    ):
        """Test consistency check for valid feature"""
        result = ConsistencyChecker.check_feature_consistency(
            db, sample_feature_with_events.feature_id
        )

        assert result["is_consistent"] is True
        assert len(result["errors"]) == 0
        assert result["current_phase"] == sample_feature_with_events.current_phase

    def test_check_feature_consistency_invalid_phase(
        self, db: Session, sample_feature: Feature
    ):
        """Test consistency check with invalid phase"""
        sample_feature.current_phase = 10  # Invalid phase
        sample_feature.status = "phase-10-in-progress"  # Match invalid phase
        db.commit()

        result = ConsistencyChecker.check_feature_consistency(
            db, sample_feature.feature_id
        )

        assert result["is_consistent"] is False
        assert any("Invalid phase" in error for error in result["errors"])

    def test_check_feature_consistency_status_mismatch(
        self, db: Session, sample_feature: Feature
    ):
        """Test consistency check with status/phase mismatch"""
        sample_feature.current_phase = 2
        sample_feature.status = "phase-1-in-progress"  # Mismatch
        db.commit()

        result = ConsistencyChecker.check_feature_consistency(
            db, sample_feature.feature_id
        )

        assert result["is_consistent"] is False
        assert any("does not match phase" in error for error in result["errors"])

    def test_check_feature_consistency_not_found(self, db: Session):
        """Test consistency check for non-existent feature"""
        result = ConsistencyChecker.check_feature_consistency(
            db, "non-existent-feature"
        )

        assert result["is_consistent"] is False
        assert any("not found" in error for error in result["errors"])

    def test_check_idempotency_key_consistency_valid(
        self, db: Session, sample_feature: Feature
    ):
        """Test idempotency key consistency check for valid state"""
        result = ConsistencyChecker.check_idempotency_key_consistency(
            db, sample_feature.feature_id
        )

        assert result["is_consistent"] is True
        assert result["orphaned_keys"] == 0

    def test_check_idempotency_key_consistency_orphaned(
        self, db: Session, sample_feature: Feature
    ):
        """Test idempotency key consistency check with orphaned keys"""
        # Create orphaned key (old processing status)
        orphaned_key = IdempotencyKey(
            key=f"test-{sample_feature.feature_id}-orphaned",
            status="processing",
            created_at=datetime.utcnow() - timedelta(minutes=10),
            ttl_expires_at=datetime.utcnow() + timedelta(days=7),
        )
        db.add(orphaned_key)
        db.commit()

        result = ConsistencyChecker.check_idempotency_key_consistency(
            db, sample_feature.feature_id
        )

        assert result["is_consistent"] is False
        assert result["orphaned_keys"] > 0


class TestStateRecoveryManager:
    """Tests for StateRecoveryManager"""

    def test_recover_feature_state_to_last_successful(
        self, db: Session, sample_feature_with_events: Feature
    ):
        """Test state recovery to last successful event"""
        # Set feature to failed state
        sample_feature_with_events.status = "failed"
        sample_feature_with_events.current_phase = 5
        db.commit()

        result = StateRecoveryManager.recover_feature_state(
            db, sample_feature_with_events.feature_id
        )

        # Should recover to phase 2 (last phase_completed event)
        assert result["recovered_phase"] == 2
        assert "approved" in result["recovered_status"]

    def test_recover_feature_state_no_successful_events(
        self, db: Session, sample_feature: Feature
    ):
        """Test state recovery with no successful events"""
        # Set feature to failed state
        sample_feature.status = "failed"
        sample_feature.current_phase = 5
        db.commit()

        result = StateRecoveryManager.recover_feature_state(
            db, sample_feature.feature_id
        )

        assert result["recovered_phase"] == 1
        assert result["recovered_status"] == "initialized"

    def test_recover_feature_state_not_found(self, db: Session):
        """Test state recovery for non-existent feature"""
        with pytest.raises(InternalServerError):
            StateRecoveryManager.recover_feature_state(db, "non-existent-feature")

    def test_cleanup_orphaned_idempotency_keys(
        self, db: Session, sample_feature: Feature
    ):
        """Test cleanup of orphaned idempotency keys"""
        # Create orphaned keys (old processing status)
        for i in range(3):
            key = IdempotencyKey(
                key=f"test-{sample_feature.feature_id}-orphaned-{i}",
                status="processing",
                created_at=datetime.utcnow() - timedelta(minutes=10),
                ttl_expires_at=datetime.utcnow() + timedelta(days=7),
            )
            db.add(key)

        db.commit()

        result = StateRecoveryManager.cleanup_orphaned_idempotency_keys(
            db, sample_feature.feature_id
        )

        assert result["cleaned_count"] == 3
        assert result["total_orphaned"] == 3

    def test_cleanup_orphaned_idempotency_keys_recent(
        self, db: Session, sample_feature: Feature
    ):
        """Test cleanup skips recent orphaned keys"""
        # Create recent key (< 5 minutes)
        key = IdempotencyKey(
            key=f"test-{sample_feature.feature_id}-recent",
            status="processing",
            created_at=datetime.utcnow() - timedelta(minutes=1),
            ttl_expires_at=datetime.utcnow() + timedelta(days=7),
        )
        db.add(key)
        db.commit()

        result = StateRecoveryManager.cleanup_orphaned_idempotency_keys(
            db, sample_feature.feature_id
        )

        assert result["cleaned_count"] == 0
        assert result["total_orphaned"] == 1


class TestTransactionRollbackHandler:
    """Tests for TransactionRollbackHandler"""

    def test_handle_llm_call_failure(self, db: Session, sample_feature: Feature):
        """Test LLM call failure handling"""
        TransactionRollbackHandler.handle_llm_call_failure(
            db,
            sample_feature.feature_id,
            1,
            "LLM API timeout",
        )

        # Verify failure event recorded
        event = (
            db.query(StateEvent)
            .filter(
                StateEvent.feature_id == sample_feature.feature_id,
                StateEvent.event_type == "failed",
            )
            .first()
        )

        assert event is not None
        assert event.payload["error_type"] == "llm_call_failure"

        # Verify feature status updated
        db.refresh(sample_feature)
        assert sample_feature.status == "failed"

    def test_handle_github_operation_failure(
        self, db: Session, sample_feature: Feature
    ):
        """Test GitHub operation failure handling"""
        TransactionRollbackHandler.handle_github_operation_failure(
            db,
            sample_feature.feature_id,
            1,
            "pr_creation",
            "GitHub API rate limit exceeded",
        )

        # Verify failure event recorded
        event = (
            db.query(StateEvent)
            .filter(
                StateEvent.feature_id == sample_feature.feature_id,
                StateEvent.event_type == "failed",
            )
            .first()
        )

        assert event is not None
        assert event.payload["error_type"] == "github_operation_failure"
        assert event.payload["operation"] == "pr_creation"

        # Verify feature status updated
        db.refresh(sample_feature)
        assert sample_feature.status == "failed"

    def test_handle_database_failure(self, db: Session, sample_feature: Feature):
        """Test database failure handling"""
        feature_id = sample_feature.feature_id

        # Call handler - should not raise
        TransactionRollbackHandler.handle_database_failure(
            db,
            feature_id,
            1,
            "Connection pool exhausted",
        )

        # Verify feature still exists
        db.expunge_all()
        refreshed_feature = db.query(Feature).filter(
            Feature.feature_id == feature_id
        ).first()
        assert refreshed_feature is not None


class TestTransactionIntegration:
    """Integration tests for transaction management"""

    def test_transaction_with_multiple_operations(
        self, db: Session, sample_feature: Feature
    ):
        """Test transaction with multiple database operations"""
        ctx = TransactionContext(db)
        with ctx:
            # Update feature
            sample_feature.status = "phase-1-approved"
            db.add(sample_feature)

            # Add state event
            event = StateEvent(
                feature_id=sample_feature.feature_id,
                phase=1,
                event_type="approved",
                payload={"phase": 1},
                timestamp=datetime.utcnow(),
            )
            db.add(event)

            ctx.commit()

        # Verify both operations committed
        db.refresh(sample_feature)
        assert sample_feature.status == "phase-1-approved"

        event = (
            db.query(StateEvent)
            .filter(
                StateEvent.feature_id == sample_feature.feature_id,
                StateEvent.event_type == "approved",
            )
            .first()
        )
        assert event is not None

    def test_consistency_check_after_recovery(
        self, db: Session, sample_feature_with_events: Feature
    ):
        """Test consistency check after state recovery"""
        # Corrupt state
        sample_feature_with_events.status = "failed"
        sample_feature_with_events.current_phase = 5
        db.commit()

        # Recover state
        StateRecoveryManager.recover_feature_state(
            db, sample_feature_with_events.feature_id
        )

        # Check consistency
        result = ConsistencyChecker.check_feature_consistency(
            db, sample_feature_with_events.feature_id
        )

        assert result["is_consistent"] is True
