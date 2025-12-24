# Email Notification Service Guide

## Overview

The Email Notification Service is a centralized system for sending notifications to team members about feature lifecycle events. It supports multiple email providers (SendGrid, AWS SES, SMTP), async delivery via Redis queue, and automatic retry logic.

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    API Endpoints                             │
│  (Feature CRUD, Review, Approval, etc.)                     │
└─────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────┐
│              EmailNotificationService                        │
│  - send_notification() → Queue to Redis                     │
│  - send_immediate() → Send directly                         │
│  - process_queue() → Process with retries                   │
└─────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────┐
│                    Redis Queue                               │
│  - Priority queue for email tasks                           │
│  - Retry tracking                                           │
│  - Status management                                        │
└─────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────┐
│              Email Provider (SendGrid/SES/SMTP)             │
│  - Actual email delivery                                    │
│  - Provider-specific error handling                         │
└─────────────────────────────────────────────────────────────┘
```

## Configuration

### Environment Variables

```env
# Email Provider Selection
EMAIL_PROVIDER=sendgrid  # Options: sendgrid, aws_ses, smtp

# From Address
EMAIL_FROM=noreply@example.com

# SendGrid Configuration
SENDGRID_API_KEY=SG.xxxxxxxxxxxxx

# AWS SES Configuration
AWS_ACCESS_KEY_ID=AKIAIOSFODNN7EXAMPLE
AWS_SECRET_ACCESS_KEY=wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY
AWS_REGION=us-east-1

# SMTP Configuration
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USERNAME=your-email@gmail.com
SMTP_PASSWORD=your-app-password
```

## API Reference

### EmailNotificationService

#### `send_notification(to_address, event_type, variables, priority=0)`

Queue an email notification for async delivery.

**Parameters:**
- `to_address` (str): Recipient email address
- `event_type` (str): Type of event (see Event Types below)
- `variables` (dict): Template variables for substitution
- `priority` (int): Queue priority (higher = processed first, default 0)

**Returns:**
- `str`: Task ID for tracking

**Example:**
```python
from email_service import get_email_service

service = get_email_service()

task_id = await service.send_notification(
    to_address="reviewer@example.com",
    event_type="pr_created",
    variables={
        "feature_name": "User Authentication",
        "phase_name": "Requirements",
        "reviewer_name": "Alice",
        "pr_link": "https://github.com/org/repo/pull/123",
        "artifact_summary": "Requirements specification",
        "feature_link": "https://app.example.com/features/abc123",
    },
    priority=5,
)
```

#### `send_immediate(to_address, subject, body, html_body=None)`

Send email immediately without queueing.

**Parameters:**
- `to_address` (str): Recipient email address
- `subject` (str): Email subject
- `body` (str): Plain text body
- `html_body` (str, optional): HTML body

**Returns:**
- `bool`: True if sent successfully, False otherwise

**Example:**
```python
success = await service.send_immediate(
    to_address="admin@example.com",
    subject="Critical Error",
    body="An error occurred during feature generation",
)
```

#### `process_queue(max_tasks=None)`

Process queued emails with retry logic.

**Parameters:**
- `max_tasks` (int, optional): Maximum tasks to process (None = all)

**Returns:**
- `int`: Number of tasks processed

**Example:**
```python
# Process all queued emails
processed = await service.process_queue()

# Process up to 10 emails
processed = await service.process_queue(max_tasks=10)
```

#### `get_queue_stats()`

Get email queue statistics.

**Returns:**
- `dict`: Statistics with keys:
  - `queued`: Number of tasks waiting to be processed
  - `processing`: Number of tasks currently being processed
  - `completed`: Number of completed tasks

**Example:**
```python
stats = service.get_queue_stats()
print(f"Queued: {stats['queued']}, Processing: {stats['processing']}, Completed: {stats['completed']}")
```

## Event Types

### 1. `pr_created`
**When:** A new PR is created for a phase
**Required Variables:**
- `feature_name`: Name of the feature
- `phase_name`: Name of the phase
- `reviewer_name`: Name of the reviewer
- `pr_link`: Link to the GitHub PR
- `artifact_summary`: Summary of the artifact
- `feature_link`: Link to the feature in the UI

**Example:**
```python
await service.send_notification(
    to_address="reviewer@example.com",
    event_type="pr_created",
    variables={
        "feature_name": "User Authentication",
        "phase_name": "Requirements",
        "reviewer_name": "Alice",
        "pr_link": "https://github.com/org/repo/pull/123",
        "artifact_summary": "Requirements specification for user auth",
        "feature_link": "https://app.example.com/features/abc123",
    },
)
```

### 2. `phase_approved`
**When:** A phase is approved and next phase is starting
**Required Variables:**
- `feature_name`: Name of the feature
- `phase_name`: Name of the approved phase
- `reviewer_name`: Name of the reviewer
- `approved_by`: Name of the person who approved
- `approval_time`: Time of approval
- `next_phase_name`: Name of the next phase
- `feature_link`: Link to the feature in the UI

### 3. `phase_rejected`
**When:** Changes are requested for a phase
**Required Variables:**
- `feature_name`: Name of the feature
- `phase_name`: Name of the phase
- `reviewer_name`: Name of the reviewer
- `feedback`: Feedback text
- `feature_link`: Link to the feature in the UI

### 4. `phase_failed`
**When:** Phase generation fails
**Required Variables:**
- `feature_name`: Name of the feature
- `phase_name`: Name of the phase
- `reviewer_name`: Name of the reviewer
- `error_message`: Error message
- `error_id`: Unique error ID
- `feature_link`: Link to the feature in the UI

### 5. `phase_regenerated`
**When:** Artifact is regenerated with feedback
**Required Variables:**
- `feature_name`: Name of the feature
- `phase_name`: Name of the phase
- `reviewer_name`: Name of the reviewer
- `regeneration_reason`: Reason for regeneration
- `feature_link`: Link to the feature in the UI

### 6. `drift_alert`
**When:** Artifact drift is detected
**Required Variables:**
- `feature_name`: Name of the feature
- `phase_name`: Name of the phase
- `reviewer_name`: Name of the reviewer
- `similarity_score`: Similarity score (0-1)
- `feature_link`: Link to the feature in the UI

### 7. `policy_violation`
**When:** Policy violation is detected
**Required Variables:**
- `feature_name`: Name of the feature
- `phase_name`: Name of the phase
- `reviewer_name`: Name of the reviewer
- `policy_name`: Name of the violated policy
- `violation_type`: Type of violation
- `severity`: Severity level (warning, error)
- `artifact_section`: Section of artifact with violation
- `feature_link`: Link to the feature in the UI

### 8. `merge_failed`
**When:** PR merge fails
**Required Variables:**
- `feature_name`: Name of the feature
- `phase_name`: Name of the phase
- `reviewer_name`: Name of the reviewer
- `error_message`: Error message
- `error_id`: Unique error ID
- `feature_link`: Link to the feature in the UI

## Retry Logic

The email service implements exponential backoff retry logic:

1. **First Attempt:** Immediate
2. **First Retry:** 2 seconds delay
3. **Second Retry:** 4 seconds delay
4. **Third Retry:** 8 seconds delay

If all 3 attempts fail, the task is marked as failed and stored for manual investigation.

## Priority Queue

Tasks can be enqueued with different priorities:

```python
# High priority (processed first)
await service.send_notification(
    to_address="admin@example.com",
    event_type="phase_failed",
    variables={...},
    priority=10,  # Higher priority
)

# Normal priority
await service.send_notification(
    to_address="reviewer@example.com",
    event_type="pr_created",
    variables={...},
    priority=0,  # Default priority
)

# Low priority
await service.send_notification(
    to_address="team@example.com",
    event_type="phase_approved",
    variables={...},
    priority=-5,  # Lower priority
)
```

## Error Handling

### Provider Not Configured

If the email provider is not configured, the service will:
1. Log a warning during initialization
2. Return `False` from `send_immediate()`
3. Still queue notifications (they will fail when processed)
4. Log errors when processing fails

### Transient Failures

Transient failures (network issues, temporary provider outages) are handled with exponential backoff retry logic.

### Permanent Failures

Permanent failures (invalid email address, authentication error) are logged and the task is marked as failed.

## Integration Examples

### In Feature Creation Endpoint

```python
from fastapi import APIRouter
from email_service import get_email_service

router = APIRouter()

@router.post("/api/features")
async def create_feature(request: FeatureCreateRequest):
    # Create feature in database
    feature = Feature(
        name=request.name,
        description=request.description,
        owner_id=current_user.user_id,
    )
    db.add(feature)
    db.commit()
    
    # Queue email notification
    service = get_email_service()
    await service.send_notification(
        to_address=reviewer.email,
        event_type="pr_created",
        variables={
            "feature_name": feature.name,
            "phase_name": "Requirements",
            "reviewer_name": reviewer.name,
            "pr_link": f"https://github.com/org/repo/pull/{pr_number}",
            "artifact_summary": "Requirements specification",
            "feature_link": f"https://app.example.com/features/{feature.feature_id}",
        },
        priority=5,
    )
    
    return {"feature_id": feature.feature_id}
```

### In Approval Endpoint

```python
@router.post("/api/features/{feature_id}/phases/{phase}/approve")
async def approve_phase(feature_id: str, phase: int):
    # Update feature status
    feature = db.query(Feature).filter(Feature.feature_id == feature_id).first()
    feature.status = f"phase-{phase}-approved"
    db.commit()
    
    # Queue approval notification
    service = get_email_service()
    await service.send_notification(
        to_address=next_reviewer.email,
        event_type="phase_approved",
        variables={
            "feature_name": feature.name,
            "phase_name": PHASE_NAMES[phase],
            "reviewer_name": next_reviewer.name,
            "approved_by": current_user.name,
            "approval_time": datetime.utcnow().isoformat(),
            "next_phase_name": PHASE_NAMES[phase + 1],
            "feature_link": f"https://app.example.com/features/{feature_id}",
        },
        priority=5,
    )
    
    return {"status": "approved"}
```

### Background Task Processing

```python
import asyncio
from email_service import get_email_service

async def process_email_queue():
    """Background task to process email queue"""
    service = get_email_service()
    
    while True:
        try:
            # Process up to 10 emails every 5 seconds
            processed = await service.process_queue(max_tasks=10)
            if processed > 0:
                logger.info(f"Processed {processed} emails")
        except Exception as e:
            logger.error(f"Error processing email queue: {e}")
        
        await asyncio.sleep(5)

# Start background task
asyncio.create_task(process_email_queue())
```

## Monitoring

### Queue Statistics

```python
service = get_email_service()
stats = service.get_queue_stats()

# Log statistics
logger.info(f"Email queue stats: {stats}")

# Alert if queue is growing
if stats['queued'] > 100:
    logger.warning(f"Email queue is growing: {stats['queued']} tasks queued")
```

### Logging

All email operations are logged with:
- Task ID for tracking
- Event type
- Recipient email
- Success/failure status
- Error details (if applicable)

Example log output:
```
INFO: Email notification queued: 550e8400-e29b-41d4-a716-446655440000 (event: pr_created, to: reviewer@example.com)
INFO: Email sent successfully: 550e8400-e29b-41d4-a716-446655440000
```

## Troubleshooting

### Emails Not Being Sent

1. **Check provider configuration:**
   ```python
   service = get_email_service()
   if service.provider is None:
       logger.error("Email provider not configured")
   ```

2. **Check queue statistics:**
   ```python
   stats = service.get_queue_stats()
   print(f"Queued: {stats['queued']}, Processing: {stats['processing']}")
   ```

3. **Check logs for errors:**
   - Look for "Email send failed" messages
   - Check provider-specific error messages

### High Queue Backlog

1. **Increase processing frequency:**
   - Reduce sleep time in background task
   - Increase `max_tasks` in `process_queue()`

2. **Check provider rate limits:**
   - SendGrid: 100 emails/second
   - AWS SES: Depends on sending limit
   - SMTP: Depends on server configuration

3. **Monitor provider status:**
   - Check provider status page
   - Verify credentials are correct

## Best Practices

1. **Use appropriate priority levels:**
   - High priority (10): Errors, critical alerts
   - Normal priority (0): Regular notifications
   - Low priority (-5): Informational messages

2. **Include all required variables:**
   - Missing variables will appear as `{{variable_name}}` in emails
   - Always validate variables before sending

3. **Use meaningful feature links:**
   - Include feature ID in link
   - Make links clickable and user-friendly

4. **Monitor queue statistics:**
   - Set up alerts for queue backlog
   - Monitor provider error rates

5. **Test with different providers:**
   - Test each provider before production
   - Verify email formatting in each provider

## Performance Considerations

- **Async delivery:** Notifications are queued and processed asynchronously to avoid blocking API requests
- **Priority queue:** High-priority notifications are processed first
- **Batch processing:** Process multiple emails in a single background task
- **Connection pooling:** Email providers handle connection pooling internally

## Security Considerations

- **Credentials:** All credentials are stored in environment variables, never in code
- **Sensitive data:** API keys and tokens are never logged
- **Email validation:** Email addresses are validated before sending
- **Rate limiting:** Respect provider rate limits to avoid account suspension
