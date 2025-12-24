"""
Verification script for State Machine & Event Recording implementation
Tests core functionality without requiring full database setup
"""

import sys
import logging
from datetime import datetime

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def verify_imports():
    """Verify all modules can be imported"""
    try:
        from state_machine import (
            IdempotencyManager,
            StateEventRecorder,
            PhaseTransitionManager,
            PHASE_NAMES,
            VALID_EVENT_TYPES,
        )
        logger.info("✓ state_machine module imports successfully")

        from state_routes import router as state_router
        logger.info("✓ state_routes module imports successfully")

        from webhook_routes import router as webhook_router
        logger.info("✓ webhook_routes module imports successfully")

        return True
    except Exception as e:
        logger.error(f"✗ Import failed: {e}")
        return False


def verify_idempotency_key_generation():
    """Verify idempotency key generation"""
    try:
        from state_machine import IdempotencyManager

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

        assert key1 == key2, "Keys should be identical for same input"
        assert len(key1) == 64, "Key should be 64 characters (SHA-256)"

        logger.info(f"✓ Idempotency key generation works: {key1[:16]}...")
        return True
    except Exception as e:
        logger.error(f"✗ Idempotency key generation failed: {e}")
        return False


def verify_phase_names():
    """Verify phase names mapping"""
    try:
        from state_machine import PHASE_NAMES

        assert len(PHASE_NAMES) == 7, "Should have 7 phases"
        assert PHASE_NAMES[1] == "Requirements", "Phase 1 should be Requirements"
        assert PHASE_NAMES[7] == "Monitoring & Ops", "Phase 7 should be Monitoring & Ops"

        logger.info(f"✓ Phase names mapping correct: {len(PHASE_NAMES)} phases")
        return True
    except Exception as e:
        logger.error(f"✗ Phase names verification failed: {e}")
        return False


def verify_event_types():
    """Verify valid event types"""
    try:
        from state_machine import VALID_EVENT_TYPES

        required_types = {
            "feature_created",
            "llm_generated",
            "pr_created",
            "approved",
            "rejected",
            "regenerated",
            "merged",
            "failed",
            "phase_transition",
        }

        assert required_types.issubset(VALID_EVENT_TYPES), "Missing required event types"

        logger.info(f"✓ Event types defined: {len(VALID_EVENT_TYPES)} types")
        return True
    except Exception as e:
        logger.error(f"✗ Event types verification failed: {e}")
        return False


def verify_error_handling():
    """Verify error handling"""
    try:
        from error_handler import (
            ConflictError,
            ValidationError,
            ErrorCode,
        )

        # Test ConflictError with custom status code
        error = ConflictError(
            message="Test conflict",
            status_code=202,
        )
        assert error.status_code == 202, "Should support custom status code"

        logger.info("✓ Error handling configured correctly")
        return True
    except Exception as e:
        logger.error(f"✗ Error handling verification failed: {e}")
        return False


def verify_redis_lock():
    """Verify Redis lock implementation"""
    try:
        from redis_client import DistributedLock

        # Just verify the class exists and has required methods
        lock = DistributedLock("test-key", timeout=30)
        assert hasattr(lock, "acquire"), "Lock should have acquire method"
        assert hasattr(lock, "release"), "Lock should have release method"
        assert hasattr(lock, "extend"), "Lock should have extend method"

        logger.info("✓ Redis lock implementation verified")
        return True
    except Exception as e:
        logger.error(f"✗ Redis lock verification failed: {e}")
        return False


def verify_api_routes():
    """Verify API routes are defined"""
    try:
        from state_routes import router as state_router
        from webhook_routes import router as webhook_router

        # Check that routers have routes
        assert len(state_router.routes) > 0, "state_router should have routes"
        assert len(webhook_router.routes) > 0, "webhook_router should have routes"

        # List routes
        logger.info(f"✓ State routes defined: {len(state_router.routes)} endpoints")
        logger.info(f"✓ Webhook routes defined: {len(webhook_router.routes)} endpoints")

        return True
    except Exception as e:
        logger.error(f"✗ API routes verification failed: {e}")
        return False


def main():
    """Run all verification checks"""
    logger.info("=" * 60)
    logger.info("State Machine & Event Recording Verification")
    logger.info("=" * 60)

    checks = [
        ("Imports", verify_imports),
        ("Idempotency Key Generation", verify_idempotency_key_generation),
        ("Phase Names", verify_phase_names),
        ("Event Types", verify_event_types),
        ("Error Handling", verify_error_handling),
        ("Redis Lock", verify_redis_lock),
        ("API Routes", verify_api_routes),
    ]

    results = []
    for name, check_func in checks:
        logger.info(f"\nChecking: {name}")
        result = check_func()
        results.append((name, result))

    logger.info("\n" + "=" * 60)
    logger.info("Verification Summary")
    logger.info("=" * 60)

    passed = sum(1 for _, result in results if result)
    total = len(results)

    for name, result in results:
        status = "✓ PASS" if result else "✗ FAIL"
        logger.info(f"{status}: {name}")

    logger.info(f"\nTotal: {passed}/{total} checks passed")

    if passed == total:
        logger.info("\n✓ All verification checks passed!")
        return 0
    else:
        logger.error(f"\n✗ {total - passed} verification check(s) failed")
        return 1


if __name__ == "__main__":
    sys.exit(main())
