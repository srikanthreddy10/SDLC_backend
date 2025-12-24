# Email Service Integration Examples

This document shows how to integrate the email notification service into API endpoints and background tasks.

## 1. Feature Creation Endpoint

When a new feature is created, send a notification to the designated reviewer.

```python
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from email_service import get_email_service
from models import Feature, User
from database import get_db

router = APIRouter()

@router.post("/api/features")
async def create_feature(
    request: FeatureCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Create a new feature and trigger Phase 1 generation"""
    
    # Create feature in database
    feature = Feature(
        name=request.name,
        description=request.description,
        current_phase=1,
        status="initialized",
        owner_id=current_user.user_id,
    )
    db.add(feature)
    db.commit()
    db.refresh(feature)
    
    # Get designated reviewer for Phase 1 (Requirements)
    # This would typically come from role mapping configuration
    reviewer = db.query(User).filter(
        User.roles.contains(["PM"])  # Phase 1 reviewer is PM
    ).first()
    
    if reviewer:
        # Queue email notification
        service = get_email_service()
        try:
            task_id = await service.send_notification(
                to_address=reviewer.email,
                event_type="pr_created",
                variables={
                    "feature_name": feature.name,
                    "phase_name": "Requirements",
                    "reviewer_name": reviewer.github_username or "Reviewer",
                    "pr_link": f"https://github.com/org/repo/pull/{pr_number}",
                    "artifact_summary": f"Requirements specification for {feature.name}",
                    "feature_link": f"https://app.example.com/features/{feature.feature_id}",
                },
                priority=5,
            )
            logger.info(f"Email notification queued: {task_id}")
        except Exception as e:
            logger.error(f"Failed to queue email notification: {e}")
            # Don't fail the feature creation if email fails
    
    return {
        "feature_id": feature.feature_id,
        "status": "initialized",
        "message": "Feature created successfully",
    }
```

## 2. Phase Approval Endpoint

When a phase is approved, send notification to the next reviewer.

```python
@router.post("/api/features/{feature_id}/phases/{phase}/approve")
async def approve_phase(
    feature_id: str,
    phase: int,
    request: ApprovalRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Approve a phase and advance to next phase"""
    
    # Validate phase
    if phase < 1 or phase > 7:
        raise HTTPException(status_code=400, detail="Invalid phase")
    
    # Get feature
    feature = db.query(Feature).filter(
        Feature.feature_id == feature_id
    ).first()
    
    if not feature:
        raise HTTPException(status_code=404, detail="Feature not found")
    
    # Update feature status
    feature.status = f"phase-{phase}-approved"
    feature.current_phase = phase + 1 if phase < 7 else 7
    
    # Record approval event
    event = StateEvent(
        feature_id=feature_id,
        phase=phase,
        event_type="approved",
        user_id=current_user.user_id,
        payload={
            "approved_by": current_user.github_username,
            "approval_time": datetime.utcnow().isoformat(),
        },
    )
    db.add(event)
    db.commit()
    
    # Get next reviewer if not last phase
    if phase < 7:
        next_phase = phase + 1
        phase_names = {
            1: "Requirements",
            2: "Architecture",
            3: "Implementation",
            4: "Test Generation",
            5: "CI/CD Pipelines",
            6: "Deployment",
            7: "Monitoring & Ops",
        }
        
        # Get reviewer for next phase based on role mapping
        role_mapping = {
            1: "PM",
            2: "Architect",
            3: "Developer",
            4: "QA",
            5: "DevOps",
            6: "DevOps",
            7: "SRE",
        }
        
        next_reviewer = db.query(User).filter(
            User.roles.contains([role_mapping[next_phase]])
        ).first()
        
        if next_reviewer:
            # Queue approval notification
            service = get_email_service()
            try:
                task_id = await service.send_notification(
                    to_address=next_reviewer.email,
                    event_type="phase_approved",
                    variables={
                        "feature_name": feature.name,
                        "phase_name": phase_names[phase],
                        "reviewer_name": next_reviewer.github_username or "Reviewer",
                        "approved_by": current_user.github_username,
                        "approval_time": datetime.utcnow().isoformat(),
                        "next_phase_name": phase_names[next_phase],
                        "feature_link": f"https://app.example.com/features/{feature_id}",
                    },
                    priority=5,
                )
                logger.info(f"Approval notification queued: {task_id}")
            except Exception as e:
                logger.error(f"Failed to queue approval notification: {e}")
    
    return {
        "status": "approved",
        "feature_id": feature_id,
        "phase": phase,
        "next_phase": phase + 1 if phase < 7 else None,
    }
```

## 3. Request Changes Endpoint

When changes are requested, send notification with feedback.

```python
@router.post("/api/features/{feature_id}/phases/{phase}/request-change")
async def request_change(
    feature_id: str,
    phase: int,
    request: RequestChangeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Request changes to a phase artifact"""
    
    # Get feature
    feature = db.query(Feature).filter(
        Feature.feature_id == feature_id
    ).first()
    
    if not feature:
        raise HTTPException(status_code=404, detail="Feature not found")
    
    # Update feature status
    feature.status = f"phase-{phase}-changes-requested"
    
    # Record event
    event = StateEvent(
        feature_id=feature_id,
        phase=phase,
        event_type="changes_requested",
        user_id=current_user.user_id,
        payload={
            "feedback": request.feedback,
            "requested_by": current_user.github_username,
        },
    )
    db.add(event)
    db.commit()
    
    # Get feature owner
    owner = db.query(User).filter(User.user_id == feature.owner_id).first()
    
    if owner:
        # Queue rejection notification
        service = get_email_service()
        try:
            task_id = await service.send_notification(
                to_address=owner.email,
                event_type="phase_rejected",
                variables={
                    "feature_name": feature.name,
                    "phase_name": phase_names[phase],
                    "reviewer_name": owner.github_username or "Developer",
                    "feedback": request.feedback,
                    "feature_link": f"https://app.example.com/features/{feature_id}",
                },
                priority=5,
            )
            logger.info(f"Rejection notification queued: {task_id}")
        except Exception as e:
            logger.error(f"Failed to queue rejection notification: {e}")
    
    return {
        "status": "changes_requested",
        "feature_id": feature_id,
        "phase": phase,
        "feedback": request.feedback,
    }
```

## 4. Phase Failure Notification

When phase generation fails, send error notification.

```python
async def handle_phase_generation_error(
    feature_id: str,
    phase: int,
    error: Exception,
    db: Session,
):
    """Handle phase generation error and send notification"""
    
    # Get feature
    feature = db.query(Feature).filter(
        Feature.feature_id == feature_id
    ).first()
    
    if not feature:
        logger.error(f"Feature not found: {feature_id}")
        return
    
    # Update feature status
    feature.status = f"phase-{phase}-failed"
    
    # Record error event
    error_id = str(uuid.uuid4())
    event = StateEvent(
        feature_id=feature_id,
        phase=phase,
        event_type="generation_failed",
        payload={
            "error_id": error_id,
            "error_message": str(error),
            "error_type": type(error).__name__,
        },
    )
    db.add(event)
    db.commit()
    
    # Get designated reviewer
    role_mapping = {
        1: "PM",
        2: "Architect",
        3: "Developer",
        4: "QA",
        5: "DevOps",
        6: "DevOps",
        7: "SRE",
    }
    
    reviewer = db.query(User).filter(
        User.roles.contains([role_mapping[phase]])
    ).first()
    
    if reviewer:
        # Queue error notification
        service = get_email_service()
        try:
            task_id = await service.send_notification(
                to_address=reviewer.email,
                event_type="phase_failed",
                variables={
                    "feature_name": feature.name,
                    "phase_name": phase_names[phase],
                    "reviewer_name": reviewer.github_username or "Reviewer",
                    "error_message": str(error),
                    "error_id": error_id,
                    "feature_link": f"https://app.example.com/features/{feature_id}",
                },
                priority=10,  # High priority for errors
            )
            logger.info(f"Error notification queued: {task_id}")
        except Exception as e:
            logger.error(f"Failed to queue error notification: {e}")
```

## 5. Background Task: Process Email Queue

Set up a background task to process the email queue periodically.

```python
import asyncio
from email_service import get_email_service

async def process_email_queue_task():
    """Background task to process email queue"""
    service = get_email_service()
    
    while True:
        try:
            # Process up to 10 emails every 5 seconds
            processed = await service.process_queue(max_tasks=10)
            
            if processed > 0:
                logger.info(f"Processed {processed} emails")
            
            # Get queue statistics
            stats = service.get_queue_stats()
            if stats['queued'] > 50:
                logger.warning(f"Email queue backlog: {stats['queued']} tasks")
            
        except Exception as e:
            logger.error(f"Error processing email queue: {e}")
        
        # Wait before next processing cycle
        await asyncio.sleep(5)

# Start background task on application startup
@app.on_event("startup")
async def startup_event():
    """Start background tasks on application startup"""
    asyncio.create_task(process_email_queue_task())
    logger.info("Email queue processing task started")
```

## 6. Drift Alert Notification

When artifact drift is detected, send alert notification.

```python
async def handle_artifact_drift(
    feature_id: str,
    phase: int,
    similarity_score: float,
    db: Session,
):
    """Handle artifact drift detection and send notification"""
    
    # Get feature
    feature = db.query(Feature).filter(
        Feature.feature_id == feature_id
    ).first()
    
    if not feature:
        return
    
    # Record drift event
    event = StateEvent(
        feature_id=feature_id,
        phase=phase,
        event_type="drift_detected",
        payload={
            "similarity_score": similarity_score,
            "threshold": 0.75,
        },
    )
    db.add(event)
    db.commit()
    
    # Get AI team for notification
    ai_team = db.query(User).filter(
        User.roles.contains(["AI_ENGINEER"])
    ).all()
    
    service = get_email_service()
    
    for team_member in ai_team:
        try:
            task_id = await service.send_notification(
                to_address=team_member.email,
                event_type="drift_alert",
                variables={
                    "feature_name": feature.name,
                    "phase_name": phase_names[phase],
                    "reviewer_name": team_member.github_username or "Engineer",
                    "similarity_score": f"{similarity_score:.2%}",
                    "feature_link": f"https://app.example.com/features/{feature_id}",
                },
                priority=7,  # Medium-high priority
            )
            logger.info(f"Drift alert queued: {task_id}")
        except Exception as e:
            logger.error(f"Failed to queue drift alert: {e}")
```

## 7. Policy Violation Notification

When policy violation is detected, send alert notification.

```python
async def handle_policy_violation(
    feature_id: str,
    phase: int,
    policy_name: str,
    violation_type: str,
    artifact_section: str,
    severity: str,
    db: Session,
):
    """Handle policy violation and send notification"""
    
    # Get feature
    feature = db.query(Feature).filter(
        Feature.feature_id == feature_id
    ).first()
    
    if not feature:
        return
    
    # Record violation
    violation = PolicyViolation(
        feature_id=feature_id,
        phase=phase,
        policy_name=policy_name,
        violation_type=violation_type,
        artifact_section=artifact_section,
        severity=severity,
    )
    db.add(violation)
    db.commit()
    
    # Get security team
    security_team = db.query(User).filter(
        User.roles.contains(["SECURITY"])
    ).all()
    
    service = get_email_service()
    
    # Set priority based on severity
    priority = 10 if severity == "error" else 5
    
    for team_member in security_team:
        try:
            task_id = await service.send_notification(
                to_address=team_member.email,
                event_type="policy_violation",
                variables={
                    "feature_name": feature.name,
                    "phase_name": phase_names[phase],
                    "reviewer_name": team_member.github_username or "Security Officer",
                    "policy_name": policy_name,
                    "violation_type": violation_type,
                    "severity": severity,
                    "artifact_section": artifact_section[:200],  # Truncate for email
                    "feature_link": f"https://app.example.com/features/{feature_id}",
                },
                priority=priority,
            )
            logger.info(f"Policy violation notification queued: {task_id}")
        except Exception as e:
            logger.error(f"Failed to queue policy violation notification: {e}")
```

## 8. Monitoring Email Queue Health

Add endpoint to monitor email queue health.

```python
@router.get("/api/admin/email-queue-stats")
async def get_email_queue_stats(
    current_user: User = Depends(get_current_user),
):
    """Get email queue statistics (admin only)"""
    
    # Check admin role
    if "ADMIN" not in current_user.roles:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    service = get_email_service()
    stats = service.get_queue_stats()
    
    return {
        "queued": stats['queued'],
        "processing": stats['processing'],
        "completed": stats['completed'],
        "total": stats['queued'] + stats['processing'] + stats['completed'],
        "provider": settings.email.provider,
        "from_address": settings.email.from_address,
    }
```

## 9. Testing Email Integration

Example test for email integration.

```python
import pytest
from unittest.mock import AsyncMock, patch

@pytest.mark.asyncio
async def test_feature_creation_sends_email(db: Session):
    """Test that feature creation sends email notification"""
    
    # Mock email service
    with patch("email_service.get_email_service") as mock_service:
        mock_service_instance = AsyncMock()
        mock_service_instance.send_notification = AsyncMock(return_value="task-123")
        mock_service.return_value = mock_service_instance
        
        # Create feature
        response = await client.post(
            "/api/features",
            json={
                "name": "Test Feature",
                "description": "Test Description",
            },
            headers={"Authorization": f"Bearer {test_token}"},
        )
        
        assert response.status_code == 200
        
        # Verify email was queued
        mock_service_instance.send_notification.assert_called_once()
        call_args = mock_service_instance.send_notification.call_args
        assert call_args.kwargs["event_type"] == "pr_created"
        assert "Test Feature" in call_args.kwargs["variables"]["feature_name"]
```

## Summary

These examples show how to integrate the email notification service into:
1. Feature creation endpoints
2. Phase approval endpoints
3. Change request endpoints
4. Error handling
5. Background task processing
6. Drift detection
7. Policy violation handling
8. Queue monitoring
9. Testing

The service is designed to be non-blocking and resilient, so failures in email sending don't affect the main API operations.
