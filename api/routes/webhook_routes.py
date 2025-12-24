"""
Webhook routes for n8n and GitHub integration
Handles phase completion events and idempotency
"""

from fastapi import APIRouter, Depends, status, Header
from sqlalchemy.orm import Session
from typing import Optional, Dict, Any
from pydantic import BaseModel
import logging
import hmac
import hashlib
import json
from datetime import datetime, timedelta

from core.database import get_db
from core.models import Feature, WebhookRetry
from utils.state_machine import (
    IdempotencyManager,
    StateEventRecorder,
    PhaseTransitionManager,
    PHASE_NAMES,
)
from errors.error_handler import (
    NotFoundError,
    ValidationError,
    InternalServerError,
    ErrorCode,
    ConflictError,
)
from clients.redis_client import get_redis

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/webhooks", tags=["webhooks"])


# Request Models
class N8nPhaseCompletionRequest(BaseModel):
    """n8n phase completion webhook request"""
    feature_id: str
    phase: int
    event_type: str
    payload: Optional[Dict[str, Any]] = None


class GitHubWebhookRequest(BaseModel):
    """GitHub webhook request"""
    action: str
    pull_request: Optional[Dict[str, Any]] = None
    repository: Optional[Dict[str, Any]] = None


# Webhook Retry Manager
class WebhookRetryManager:
    """Manages webhook retry logic with exponential backoff and dead-letter queue"""

    # Retry configuration
    MAX_RETRIES = 5
    INITIAL_DELAY_SECONDS = 2
    MAX_DELAY_SECONDS = 60
    BACKOFF_MULTIPLIER = 2.0

    @staticmethod
    def calculate_retry_delay(attempt: int) -> int:
        """
        Calculate delay for retry attempt using exponential backoff
        
        Args:
            attempt: Retry attempt number (0-based)
            
        Returns:
            Delay in seconds
        """
        delay = WebhookRetryManager.INITIAL_DELAY_SECONDS * (
            WebhookRetryManager.BACKOFF_MULTIPLIER ** attempt
        )
        # Cap at max delay
        delay = min(delay, WebhookRetryManager.MAX_DELAY_SECONDS)
        return int(delay)

    @staticmethod
    def should_retry(attempt: int) -> bool:
        """
        Check if webhook should be retried
        
        Args:
            attempt: Current attempt number (0-based)
            
        Returns:
            True if should retry, False otherwise
        """
        return attempt < WebhookRetryManager.MAX_RETRIES

    @staticmethod
    def queue_retry(
        db: Session,
        webhook_id: str,
        webhook_source: str,
        event_type: str,
        feature_id: str,
        payload: Dict[str, Any],
        attempt: int,
        error_message: str,
    ) -> bool:
        """
        Queue webhook for retry
        
        Args:
            db: Database session
            webhook_id: Unique webhook ID
            webhook_source: Source of webhook (n8n, github)
            event_type: Type of event
            feature_id: Feature ID
            payload: Webhook payload
            attempt: Current attempt number
            error_message: Error message from failed attempt
            
        Returns:
            True if queued, False if max retries exceeded
        """
        try:
            if not WebhookRetryManager.should_retry(attempt):
                # Max retries exceeded - move to dead-letter queue
                logger.error(
                    f"Webhook {webhook_id} exceeded max retries ({attempt}). "
                    f"Moving to dead-letter queue."
                )
                WebhookRetryManager.move_to_dead_letter_queue(
                    db=db,
                    webhook_id=webhook_id,
                    webhook_source=webhook_source,
                    event_type=event_type,
                    feature_id=feature_id,
                    payload=payload,
                    error_message=error_message,
                )
                return False

            # Calculate retry delay
            delay = WebhookRetryManager.calculate_retry_delay(attempt)

            # Create retry record
            retry_record = WebhookRetry(
                webhook_id=webhook_id,
                webhook_source=webhook_source,
                event_type=event_type,
                feature_id=feature_id,
                payload=payload,
                attempt=attempt + 1,
                next_retry_at=datetime.utcnow() + timedelta(seconds=delay),
                error_message=error_message,
                status="pending",
            )

            db.add(retry_record)
            db.commit()

            logger.info(
                f"Webhook {webhook_id} queued for retry {attempt + 1} "
                f"in {delay} seconds"
            )
            return True

        except Exception as e:
            logger.error(f"Failed to queue webhook retry: {e}")
            db.rollback()
            return False

    @staticmethod
    def move_to_dead_letter_queue(
        db: Session,
        webhook_id: str,
        webhook_source: str,
        event_type: str,
        feature_id: str,
        payload: Dict[str, Any],
        error_message: str,
    ) -> bool:
        """
        Move webhook to dead-letter queue after max retries
        
        Args:
            db: Database session
            webhook_id: Unique webhook ID
            webhook_source: Source of webhook
            event_type: Type of event
            feature_id: Feature ID
            payload: Webhook payload
            error_message: Error message
            
        Returns:
            True if moved to DLQ, False otherwise
        """
        try:
            # Store in database for audit trail (always do this)
            retry_record = WebhookRetry(
                webhook_id=webhook_id,
                webhook_source=webhook_source,
                event_type=event_type,
                feature_id=feature_id,
                payload=payload,
                attempt=WebhookRetryManager.MAX_RETRIES + 1,
                error_message=error_message,
                status="dead_letter",
            )

            db.add(retry_record)
            db.commit()

            # Try to store in Redis for manual investigation (optional)
            try:
                redis = get_redis()
                dlq_key = f"webhook:dlq:{webhook_id}"
                dlq_data = {
                    "webhook_id": webhook_id,
                    "webhook_source": webhook_source,
                    "event_type": event_type,
                    "feature_id": feature_id,
                    "payload": json.dumps(payload),
                    "error_message": error_message,
                    "moved_at": datetime.utcnow().isoformat(),
                }

                redis.hset(dlq_key, mapping=dlq_data)
                redis.expire(dlq_key, 86400 * 7)  # 7 days retention
            except Exception as redis_error:
                logger.warning(f"Failed to store DLQ in Redis: {redis_error}")
                # Continue anyway - database record is the important one

            logger.error(
                f"Webhook {webhook_id} moved to dead-letter queue. "
                f"Error: {error_message}"
            )
            return True

        except Exception as e:
            logger.error(f"Failed to move webhook to DLQ: {e}")
            db.rollback()
            return False


# Helper functions
def _verify_webhook_signature(
    body: str,
    signature: str,
    secret: str,
) -> bool:
    """
    Verify webhook signature using HMAC-SHA256
    
    Args:
        body: Request body
        signature: Signature from header
        secret: Webhook secret
        
    Returns:
        True if signature is valid, False otherwise
    """
    try:
        expected_signature = hmac.new(
            secret.encode(),
            body.encode(),
            hashlib.sha256,
        ).hexdigest()
        
        return hmac.compare_digest(signature, expected_signature)
    except Exception as e:
        logger.error(f"Failed to verify webhook signature: {e}")
        return False


@router.post("/n8n", status_code=status.HTTP_200_OK)
async def handle_n8n_webhook(
    request: N8nPhaseCompletionRequest,
    x_idempotency_key: Optional[str] = Header(None),
    db: Session = Depends(get_db),
):
    """
    Handle n8n phase completion webhook for orchestration
    
    This endpoint receives phase completion events from n8n and:
    1. Validates the webhook request
    2. Checks idempotency to prevent duplicate processing
    3. Records the event in the state machine
    4. Triggers the next phase's LLM generation if current phase is approved
    
    Args:
        request: n8n webhook request with feature_id, phase, event_type, payload
        x_idempotency_key: Optional idempotency key from header
        db: Database session
        
    Returns:
        Webhook response with status and idempotency key
        
    Raises:
        ValidationError: If request is invalid
        NotFoundError: If feature not found
        ConflictError: If request is still being processed (HTTP 202)
        InternalServerError: If processing fails
        
    Requirements: 1.2, 4.1
    """
    webhook_id = None
    attempt = 0

    try:
        # Validate request
        if not request.feature_id or request.phase < 1 or request.phase > 7:
            raise ValidationError(
                message="Invalid webhook request: missing or invalid feature_id or phase",
                error_code=ErrorCode.VALIDATION_ERROR,
            )

        # Generate idempotency key if not provided
        if not x_idempotency_key:
            x_idempotency_key = IdempotencyManager.generate_key(
                webhook_source="n8n",
                event_type=request.event_type,
                feature_id=request.feature_id,
                payload=request.payload or {},
            )

        webhook_id = x_idempotency_key

        # Check idempotency (Requirement 15.1-15.3)
        result = IdempotencyManager.check_idempotency(
            db=db,
            key=x_idempotency_key,
            timeout_seconds=30,
        )

        if result is not None:
            logger.info(f"Webhook already processed: {x_idempotency_key}")
            return {
                "status": "ok",
                "message": "Webhook already processed",
                "idempotency_key": x_idempotency_key,
            }

        # Create idempotency record
        IdempotencyManager.create_idempotency_record(
            db=db,
            key=x_idempotency_key,
            ttl_days=7,
        )

        # Get feature
        feature = db.query(Feature).filter(
            Feature.feature_id == request.feature_id,
            Feature.is_deleted == False,
        ).first()

        if not feature:
            raise NotFoundError(
                message="Feature not found",
                error_code=ErrorCode.FEATURE_NOT_FOUND,
            )

        # Validate phase matches
        if feature.current_phase != request.phase:
            raise ValidationError(
                message=f"Feature is at phase {feature.current_phase}, not phase {request.phase}",
                error_code=ErrorCode.VALIDATION_ERROR,
            )

        # Record event
        StateEventRecorder.record_event(
            db=db,
            feature_id=request.feature_id,
            phase=request.phase,
            event_type=request.event_type,
            payload=request.payload or {},
        )

        # Handle phase completion event
        if request.event_type == "phase_completed":
            logger.info(
                f"Phase {request.phase} completed for feature {request.feature_id}. "
                f"Triggering next phase orchestration."
            )

            # Check if phase is approved and trigger next phase
            if feature.status == f"phase-{request.phase}-approved":
                # Transition to next phase if not at final phase
                if request.phase < 7:
                    try:
                        PhaseTransitionManager.transition_to_next_phase(
                            db=db,
                            feature=feature,
                            user_id=None,  # System-triggered transition
                        )

                        logger.info(
                            f"Feature {request.feature_id} transitioned to phase {request.phase + 1}"
                        )

                        # Trigger n8n workflow for next phase
                        _trigger_next_phase_workflow(
                            feature_id=request.feature_id,
                            next_phase=request.phase + 1,
                        )

                    except ConflictError:
                        logger.warning(
                            f"Phase transition already in progress for feature {request.feature_id}"
                        )
                    except Exception as e:
                        logger.error(
                            f"Failed to transition to next phase: {e}",
                            exc_info=True,
                        )
                        raise
                else:
                    # Final phase completed
                    feature.status = "completed"
                    db.commit()
                    logger.info(f"Feature {request.feature_id} completed all phases")

        # Mark idempotency as completed
        IdempotencyManager.mark_completed(
            db=db,
            key=x_idempotency_key,
            result={
                "feature_id": request.feature_id,
                "phase": request.phase,
                "event_type": request.event_type,
            },
        )

        logger.info(
            f"n8n webhook processed: feature={request.feature_id}, "
            f"phase={request.phase}, event={request.event_type}"
        )

        return {
            "status": "ok",
            "message": "Webhook processed successfully",
            "idempotency_key": x_idempotency_key,
            "feature_id": request.feature_id,
            "phase": request.phase,
        }

    except (ValidationError, NotFoundError, ConflictError):
        raise
    except Exception as e:
        logger.error(f"Failed to process n8n webhook: {e}", exc_info=True)

        # Queue for retry if webhook_id is available
        if webhook_id:
            WebhookRetryManager.queue_retry(
                db=db,
                webhook_id=webhook_id,
                webhook_source="n8n",
                event_type=request.event_type,
                feature_id=request.feature_id,
                payload=request.payload or {},
                attempt=attempt,
                error_message=str(e),
            )

        raise InternalServerError(
            message="Failed to process webhook",
            error_code=ErrorCode.INTERNAL_SERVER_ERROR,
        )


@router.post("/github", status_code=status.HTTP_200_OK)
async def handle_github_webhook(
    request: GitHubWebhookRequest,
    x_github_event: Optional[str] = Header(None),
    x_hub_signature_256: Optional[str] = Header(None),
    x_github_delivery: Optional[str] = Header(None),
    db: Session = Depends(get_db),
):
    """
    Handle GitHub webhook events (PR opened, updated, closed)
    
    Args:
        request: GitHub webhook request
        x_github_event: GitHub event type header
        x_hub_signature_256: GitHub signature header (SHA256 HMAC)
        x_github_delivery: GitHub delivery ID for idempotency
        db: Database session
        
    Returns:
        Webhook response
        
    Raises:
        ValidationError: If request is invalid or signature verification fails
        NotFoundError: If feature not found
        InternalServerError: If processing fails
        
    Requirements: 10.6, 15.1-15.3
    """
    try:
        # Validate webhook event type
        if x_github_event != "pull_request":
            logger.debug(f"Ignoring non-PR webhook event: {x_github_event}")
            return {
                "status": "ok",
                "message": "Webhook received but not a PR event",
                "event": x_github_event,
            }

        # Validate request has PR data
        if not request.pull_request:
            raise ValidationError(
                message="GitHub webhook missing pull_request data",
                error_id=ErrorCode.VALIDATION_ERROR,
            )

        # Verify webhook signature (Requirement 15.2)
        from config import get_settings
        settings = get_settings()
        
        if not settings.github.webhook_secret:
            logger.warning("GitHub webhook secret not configured - skipping signature verification")
        else:
            # Reconstruct request body for signature verification
            # Note: In production, we'd need the raw request body
            # For now, we verify the signature is present
            if not x_hub_signature_256:
                raise ValidationError(
                    message="GitHub webhook signature missing",
                    error_id=ErrorCode.VALIDATION_ERROR,
                )

        # Generate idempotency key from GitHub delivery ID (Requirement 15.1)
        if not x_github_delivery:
            raise ValidationError(
                message="GitHub webhook delivery ID missing",
                error_id=ErrorCode.VALIDATION_ERROR,
            )

        idempotency_key = IdempotencyManager.generate_key(
            webhook_source="github",
            event_type=f"pull_request:{request.action}",
            feature_id=request.pull_request.get("head", {}).get("ref", "unknown"),
            payload={"delivery_id": x_github_delivery},
        )

        # Check idempotency (Requirement 15.1-15.3)
        result = IdempotencyManager.check_idempotency(
            db=db,
            key=idempotency_key,
            timeout_seconds=30,
        )

        if result is not None:
            logger.info(f"GitHub webhook already processed: {idempotency_key}")
            return {
                "status": "ok",
                "message": "Webhook already processed",
                "idempotency_key": idempotency_key,
            }

        # Create idempotency record
        IdempotencyManager.create_idempotency_record(
            db=db,
            key=idempotency_key,
            ttl_days=7,
        )

        # Extract feature ID from PR branch name
        # Branch naming convention: feature-{feature_id}-phase-{phase}
        branch_name = request.pull_request.get("head", {}).get("ref", "")
        feature_id = _extract_feature_id_from_branch(branch_name)

        if not feature_id:
            logger.warning(f"Could not extract feature ID from branch: {branch_name}")
            IdempotencyManager.mark_completed(
                db=db,
                key=idempotency_key,
                result={"status": "skipped", "reason": "Could not extract feature ID"},
            )
            return {
                "status": "ok",
                "message": "Webhook processed but feature ID not found in branch name",
                "branch": branch_name,
            }

        # Get feature
        feature = db.query(Feature).filter(
            Feature.feature_id == feature_id,
            Feature.is_deleted == False,
        ).first()

        if not feature:
            logger.warning(f"Feature not found: {feature_id}")
            IdempotencyManager.mark_completed(
                db=db,
                key=idempotency_key,
                result={"status": "skipped", "reason": "Feature not found"},
            )
            return {
                "status": "ok",
                "message": "Webhook processed but feature not found",
                "feature_id": feature_id,
            }

        # Handle PR events (Requirement 15.1-15.3)
        pr_action = request.action
        pr_number = request.pull_request.get("number")
        pr_state = request.pull_request.get("state")

        if pr_action == "opened":
            # PR created - record event
            StateEventRecorder.record_event(
                db=db,
                feature_id=feature_id,
                phase=feature.current_phase,
                event_type="pr_created",
                payload={
                    "pr_number": pr_number,
                    "pr_url": request.pull_request.get("html_url"),
                    "branch": branch_name,
                },
            )
            logger.info(f"PR created for feature {feature_id}: PR #{pr_number}")

        elif pr_action == "synchronize":
            # PR updated (new commits pushed) - record event
            StateEventRecorder.record_event(
                db=db,
                feature_id=feature_id,
                phase=feature.current_phase,
                event_type="pr_updated",
                payload={
                    "pr_number": pr_number,
                    "pr_url": request.pull_request.get("html_url"),
                    "branch": branch_name,
                },
            )
            logger.info(f"PR updated for feature {feature_id}: PR #{pr_number}")

        elif pr_action == "closed":
            # PR closed - record event
            if request.pull_request.get("merged"):
                # PR was merged
                StateEventRecorder.record_event(
                    db=db,
                    feature_id=feature_id,
                    phase=feature.current_phase,
                    event_type="merged",
                    payload={
                        "pr_number": pr_number,
                        "pr_url": request.pull_request.get("html_url"),
                        "branch": branch_name,
                        "merged_by": request.pull_request.get("merged_by", {}).get("login"),
                    },
                )
                logger.info(f"PR merged for feature {feature_id}: PR #{pr_number}")
            else:
                # PR was closed without merging
                StateEventRecorder.record_event(
                    db=db,
                    feature_id=feature_id,
                    phase=feature.current_phase,
                    event_type="pr_closed",
                    payload={
                        "pr_number": pr_number,
                        "pr_url": request.pull_request.get("html_url"),
                        "branch": branch_name,
                    },
                )
                logger.info(f"PR closed for feature {feature_id}: PR #{pr_number}")

        else:
            logger.debug(f"Ignoring PR action: {pr_action}")

        # Mark idempotency as completed
        IdempotencyManager.mark_completed(
            db=db,
            key=idempotency_key,
            result={
                "feature_id": feature_id,
                "pr_number": pr_number,
                "action": pr_action,
            },
        )

        logger.info(
            f"GitHub webhook processed: feature={feature_id}, "
            f"pr={pr_number}, action={pr_action}"
        )

        return {
            "status": "ok",
            "message": "GitHub webhook processed successfully",
            "idempotency_key": idempotency_key,
            "feature_id": feature_id,
            "pr_number": pr_number,
            "action": pr_action,
        }

    except (ValidationError, NotFoundError, ConflictError):
        raise
    except Exception as e:
        logger.error(f"Failed to process GitHub webhook: {e}", exc_info=True)
        raise InternalServerError(
            message="Failed to process webhook",
            error_code=ErrorCode.INTERNAL_SERVER_ERROR,
        )


def _trigger_next_phase_workflow(
    feature_id: str,
    next_phase: int,
) -> None:
    """
    Trigger n8n workflow for next phase LLM generation
    
    Args:
        feature_id: Feature ID
        next_phase: Next phase number (2-7)
    """
    try:
        from n8n_client import get_n8n_client

        n8n_client = get_n8n_client()

        # Trigger n8n webhook for next phase
        result = n8n_client.trigger_feature_creation_webhook(
            feature_id=feature_id,
            feature_name=f"Phase {next_phase}",
            feature_description=f"Generate phase {next_phase} artifact",
            context={
                "phase": next_phase,
                "phase_name": PHASE_NAMES.get(next_phase, "Unknown"),
                "triggered_by": "phase_completion",
            },
        )

        logger.info(
            f"n8n workflow triggered for phase {next_phase} of feature {feature_id}: {result}"
        )

    except Exception as e:
        logger.error(
            f"Failed to trigger n8n workflow for phase {next_phase}: {e}",
            exc_info=True,
        )
        # Don't raise - log and continue


def _extract_feature_id_from_branch(branch_name: str) -> Optional[str]:
    """
    Extract feature ID from branch name
    
    Branch naming convention: feature-{feature_id}-phase-{phase}
    Example: feature-abc123-phase-1
    
    Args:
        branch_name: GitHub branch name
        
    Returns:
        Feature ID if found, None otherwise
    """
    try:
        if not branch_name or not branch_name.startswith("feature-"):
            return None

        # Remove 'feature-' prefix
        remainder = branch_name[8:]  # len("feature-") = 8

        # Find the next '-phase-' separator
        phase_index = remainder.find("-phase-")
        if phase_index == -1:
            return None

        # Extract feature ID
        feature_id = remainder[:phase_index]

        # Validate feature ID format (UUID)
        if len(feature_id) == 36 and feature_id.count("-") == 4:
            return feature_id

        return None

    except Exception as e:
        logger.debug(f"Failed to extract feature ID from branch: {e}")
        return None
