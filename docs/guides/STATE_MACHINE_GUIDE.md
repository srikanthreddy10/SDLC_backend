# State Machine & Event Recording Guide

## Overview

The State Machine & Event Recording system manages the complete lifecycle of features through seven sequential phases. It provides:

- **Phase Transitions**: Controlled progression through phases with validation
- **Event Recording**: Complete audit trail of all lifecycle events
- **Idempotency**: Prevents duplicate webhook processing
- **Distributed Locks**: Ensures atomic operations and prevents race conditions
- **Event History**: Queryable timeline of all feature events

## Architecture

### Core Components

```
┌─────────────────────────────────────────────────────────┐
│                    API Routes                           │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  │
│  │ State Routes │  │ Webhook      │  │ Feature      │  │
│  │ (Approval,   │  │ Routes       │  │ Routes       │  │
│  │  Rejection,  │  │ (n8n, GitHub)│  │ (CRUD)       │  │
│  │  Transition) │  │              │  │              │  │
│  └──────────────┘  └──────────────┘  └──────────────┘  │
└─────────────────────────────────────────────────────────┘
                          ↓
┌─────────────────────────────────────────────────────────┐
│              State Machine Service                      │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  │
│  │ Idempotency  │  │ State Event  │  │ Phase        │  │
│  │ Manager      │  │ Recorder     │  │ Transition   │  │
│  │              │  │              │  │ Manager      │  │
│  └──────────────┘  └──────────────┘  └──────────────┘  │
└─────────────────────────────────────────────────────────┘
                          ↓
┌─────────────────────────────────────────────────────────┐
│              Data & Infrastructure                      │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  │
│  │ PostgreSQL   │  │ Redis        │  │ Logging      │  │
│  │ (Events,     │  │ (Locks,      │  │ (Audit)      │  │
│  │  Idempotency)│  │  Queues)     │  │              │  │
│  └──────────────┘  └──────────────┘  └──────────────┘  │
└─────────────────────────────────────────────────────────┘
```

## Phase Lifecycle

### Phase Progression

```
1. Requirements
    ↓ (approved)
2. Architecture
    ↓ (approved)
3. Implementation
    ↓ (approved)
4. Test Generation
    ↓ (approved)
5. CI/CD Pipelines
    ↓ (approved)
6. Deployment
    ↓ (approved)
7. Monitoring & Ops
    ↓ (approved)
COMPLETED
```

### Feature Status Values

```
initialized
    ↓
phase-1-in-progress → phase-1-approved
    ↓
phase-2-in-progress → phase-2-approved
    ↓
phase-3-in-progress → phase-3-approved
    ↓
phase-4-in-progress → phase-4-approved
    ↓
phase-5-in-progress → phase-5-approved
    ↓
phase-6-in-progress → phase-6-approved
    ↓
phase-7-in-progress → phase-7-approved
    ↓
completed

(At any point: failed, merge-failed)
```

## API Endpoints

### Event History

#### GET /api/features/{feature_id}/history
Retrieve paginated event history for a feature.

**Query Parameters:**
- `page` (int, default=1): Page number
- `page_size` (int, default=20, max=100): Items per page
- `phase` (int, optional): Filter by phase (1-7)
- `event_type` (str, optional): Filter by event type

**Response:**
```json
{
  "events": [
    {
      "event_id": "event-123",
      "feature_id": "feature-123",
      "phase": 1,
      "event_type": "llm_generated",
      "timestamp": "2024-01-15T10:30:00",
      "user_id": "user-123",
      "payload": {
        "artifact": "requirements.md",
        "tokens_used": 1500
      }
    }
  ],
  "total": 42,
  "page": 1,
  "page_size": 20,
  "total_pages": 3
}
```

#### GET /api/features/{feature_id}/phases/{phase}/events
Get all events for a specific phase.

**Response:**
```json
[
  {
    "event_id": "event-123",
    "feature_id": "feature-123",
    "phase": 1,
    "event_type": "llm_generated",
    "timestamp": "2024-01-15T10:30:00",
    "user_id": "user-123",
    "payload": {}
  }
]
```

### Phase Approval

#### POST /api/features/{feature_id}/phases/{phase}/approve
Approve the current phase and prepare for next phase.

**Request:**
```json
{}
```

**Response:**
```json
{
  "feature_id": "feature-123",
  "from_phase": 1,
  "to_phase": 1,
  "status": "phase-1-approved",
  "message": "Phase 1 (Requirements) approved successfully"
}
```

**Error Responses:**
- 409 Conflict: Approval already in progress (HTTP 202 if still processing)
- 400 Validation Error: Phase cannot be approved
- 403 Forbidden: Insufficient permissions

### Phase Rejection

#### POST /api/features/{feature_id}/phases/{phase}/reject
Reject the current phase and request changes.

**Request:**
```json
{
  "reason": "Needs more detail on authentication flow"
}
```

**Response:**
```json
{
  "feature_id": "feature-123",
  "phase": 1,
  "status": "phase-1-in-progress",
  "message": "Phase 1 (Requirements) rejected. Changes requested.",
  "reason": "Needs more detail on authentication flow"
}
```

### Phase Transition

#### POST /api/features/{feature_id}/phases/{phase}/transition
Transition to the next phase (after approval).

**Request:**
```json
{}
```

**Response:**
```json
{
  "feature_id": "feature-123",
  "from_phase": 1,
  "to_phase": 2,
  "status": "phase-2-in-progress",
  "message": "Transitioned to Phase 2 (Architecture)"
}
```

## Webhook Integration

### n8n Webhook

#### POST /api/webhooks/n8n
Receive phase completion events from n8n.

**Request:**
```json
{
  "feature_id": "feature-123",
  "phase": 1,
  "event_type": "llm_generated",
  "payload": {
    "artifact_url": "https://github.com/...",
    "tokens_used": 1500,
    "generation_time_ms": 5000
  }
}
```

**Headers:**
- `X-Idempotency-Key` (optional): Custom idempotency key

**Response:**
```json
{
  "status": "ok",
  "message": "Webhook processed successfully",
  "idempotency_key": "abc123...",
  "feature_id": "feature-123",
  "phase": 1
}
```

**Status Codes:**
- 200 OK: Successfully processed
- 202 Accepted: Still processing (idempotency key exists with processing status)
- 400 Bad Request: Invalid request
- 404 Not Found: Feature not found
- 500 Internal Server Error: Processing failed

### GitHub Webhook

#### POST /api/webhooks/github
Receive GitHub webhook events (PR creation, merge, etc.).

**Headers:**
- `X-GitHub-Event`: Event type (pull_request, push, etc.)
- `X-Hub-Signature-256`: HMAC signature

**Response:**
```json
{
  "status": "ok",
  "message": "GitHub webhook received",
  "event": "pull_request"
}
```

## Event Types

### Valid Event Types

```
feature_created      - Feature created by user
llm_generated        - LLM generated artifact
pr_created           - GitHub PR created
pr_updated           - GitHub PR updated
approved             - Phase approved by reviewer
rejected             - Phase rejected with feedback
regenerated          - Artifact regenerated with feedback
merged               - GitHub PR merged
failed               - Operation failed
rollback             - Artifact rolled back to previous version
phase_transition     - Feature transitioned to next phase
```

## Idempotency

### Key Generation

Idempotency keys are generated from:
- Webhook source (n8n, github)
- Event type
- Feature ID
- Event payload

```python
key = SHA256(f"{source}:{event_type}:{feature_id}:{json.dumps(payload)}")
```

### Processing Flow

```
1. Webhook received
   ↓
2. Generate/extract idempotency key
   ↓
3. Check if key exists in database
   ├─ If completed: Return cached result (HTTP 200)
   ├─ If processing: Return 202 Accepted (wait up to 30s)
   └─ If not found: Continue
   ↓
4. Create processing record
   ↓
5. Process event
   ↓
6. Mark as completed with result
   ↓
7. Return success (HTTP 200)
```

### TTL & Cleanup

- Idempotency keys stored for 7 days
- Automatic cleanup via database TTL
- Processing timeout: 30 seconds

## Distributed Locks

### Lock Mechanism

Uses Redis with Lua scripts for atomic operations:

```
SET lock_key token NX EX 30
```

### Lock Keys

- Phase transitions: `lock:feature:{feature_id}:phase-transition`
- Phase approvals: `lock:feature:{feature_id}:phase-{phase}-approval`

### Lock Lifecycle

```
1. Acquire lock (SET NX)
   ├─ Success: Proceed with operation
   └─ Failure: Return 409 Conflict
   ↓
2. Perform operation
   ├─ Success: Continue
   └─ Failure: Rollback transaction
   ↓
3. Release lock (DEL with token verification)
   ├─ Success: Operation complete
   └─ Failure: Lock expired (auto-release after 30s)
```

### Lock Timeout

- Default: 30 seconds
- Prevents deadlocks
- Auto-release on expiration

## Database Schema

### StateEvent Table

```sql
CREATE TABLE state_events (
  event_id VARCHAR(36) PRIMARY KEY,
  feature_id VARCHAR(36) NOT NULL,
  phase INTEGER NOT NULL,
  event_type VARCHAR(50) NOT NULL,
  timestamp TIMESTAMP NOT NULL,
  user_id VARCHAR(36),
  payload JSON NOT NULL,
  
  FOREIGN KEY (feature_id) REFERENCES features(feature_id),
  FOREIGN KEY (user_id) REFERENCES users(user_id),
  
  INDEX idx_state_event_feature_phase (feature_id, phase),
  INDEX idx_state_event_feature_timestamp (feature_id, timestamp),
  INDEX idx_state_event_type_timestamp (event_type, timestamp)
);
```

### IdempotencyKey Table

```sql
CREATE TABLE idempotency_keys (
  key VARCHAR(64) PRIMARY KEY,
  status VARCHAR(20) NOT NULL,
  result JSON,
  created_at TIMESTAMP NOT NULL,
  ttl_expires_at TIMESTAMP NOT NULL,
  
  INDEX idx_idempotency_status_expires (status, ttl_expires_at)
);
```

## Error Handling

### Error Codes

| Code | HTTP | Description |
|------|------|-------------|
| VALIDATION_ERROR | 400 | Invalid request data |
| UNAUTHORIZED | 401 | Authentication required |
| FORBIDDEN | 403 | Insufficient permissions |
| NOT_FOUND | 404 | Feature not found |
| CONFLICT | 409 | Operation conflict (e.g., approval in progress) |
| RATE_LIMIT_EXCEEDED | 429 | Rate limit exceeded |
| INTERNAL_SERVER_ERROR | 500 | Server error |

### Error Response Format

```json
{
  "error_id": "550e8400-e29b-41d4-a716-446655440000",
  "error_code": "VALIDATION_ERROR",
  "message": "Feature is at phase 1, not phase 2",
  "details": {
    "current_phase": 1,
    "requested_phase": 2
  },
  "timestamp": "2024-01-15T10:30:00Z"
}
```

## Usage Examples

### Approve a Phase

```bash
curl -X POST http://localhost:8000/api/features/feature-123/phases/1/approve \
  -H "Authorization: Bearer {token}" \
  -H "Content-Type: application/json"
```

### Get Event History

```bash
curl http://localhost:8000/api/features/feature-123/history?page=1&page_size=20 \
  -H "Authorization: Bearer {token}"
```

### Send n8n Webhook

```bash
curl -X POST http://localhost:8000/api/webhooks/n8n \
  -H "Content-Type: application/json" \
  -H "X-Idempotency-Key: abc123..." \
  -d '{
    "feature_id": "feature-123",
    "phase": 1,
    "event_type": "llm_generated",
    "payload": {
      "artifact_url": "https://github.com/...",
      "tokens_used": 1500
    }
  }'
```

## Best Practices

### 1. Idempotency Keys
- Always include `X-Idempotency-Key` header in webhook requests
- Use consistent key generation for retries
- Keys are valid for 7 days

### 2. Error Handling
- Implement exponential backoff for retries
- Log error_id for support reference
- Handle 202 Accepted responses (still processing)

### 3. Concurrency
- Don't retry immediately on 409 Conflict
- Wait for lock timeout (30 seconds) before retry
- Use distributed locks for critical operations

### 4. Monitoring
- Track event processing latency
- Monitor lock contention
- Alert on repeated failures

### 5. Audit Trail
- Review event history for debugging
- Track user actions via user_id
- Export history for compliance

## Troubleshooting

### Issue: 409 Conflict on Approval

**Cause:** Approval already in progress

**Solution:**
1. Wait 30 seconds for lock to expire
2. Check event history for previous approval
3. Verify feature status

### Issue: 202 Accepted on Webhook

**Cause:** Webhook still being processed

**Solution:**
1. Wait up to 30 seconds
2. Retry with same idempotency key
3. Check event history for completion

### Issue: Missing Events in History

**Cause:** Events not recorded or filtered out

**Solution:**
1. Check phase and event_type filters
2. Verify pagination (page, page_size)
3. Check database for StateEvent records

### Issue: Lock Timeout

**Cause:** Operation took longer than 30 seconds

**Solution:**
1. Optimize operation performance
2. Increase lock timeout (if needed)
3. Break operation into smaller steps

## Performance Tuning

### Database Indexes
- Ensure indexes exist on feature_id, phase, timestamp
- Monitor query performance
- Add indexes for custom filters

### Redis Configuration
- Connection pooling: min 5, max 20
- Monitor lock contention
- Use Redis persistence for reliability

### Pagination
- Default page_size: 20
- Maximum page_size: 100
- Use offset-based pagination for large datasets

## Security

### Access Control
- RBAC checks on all endpoints
- Owner or admin verification
- User ID tracking for audit

### Data Protection
- Sensitive data redaction in logs
- Transaction isolation (SERIALIZABLE)
- Atomic operations with rollback

### Webhook Security
- Idempotency prevents replay attacks
- Signature verification for GitHub
- Rate limiting ready

## Future Enhancements

1. **Event Streaming**: Real-time event notifications via WebSocket
2. **Event Replay**: Ability to replay events for debugging
3. **Advanced Filtering**: Complex queries on event history
4. **Batch Operations**: Bulk phase transitions
5. **Event Export**: Export history to CSV/JSON
6. **Metrics**: Event processing metrics and dashboards
