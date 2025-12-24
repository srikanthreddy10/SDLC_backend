# Review & Approval API Contract

## Base URL
```
/api/features
```

## Authentication
All endpoints require JWT Bearer token in Authorization header:
```
Authorization: Bearer <jwt_token>
```

---

## Endpoints

### 1. Get Phase Artifact

**Endpoint:** `GET /api/features/{feature_id}/phases/{phase}`

**Description:** Retrieve the latest artifact for a specific phase

**Path Parameters:**
- `feature_id` (string, required): Feature ID
- `phase` (integer, required): Phase number (1-7)

**Query Parameters:** None

**Request Body:** None

**Response (200 OK):**
```json
{
  "feature_id": "550e8400-e29b-41d4-a716-446655440000",
  "phase": 1,
  "phase_name": "Requirements",
  "artifact_content": "# Requirements\n\n## User Stories\n...",
  "artifact_type": "markdown",
  "version_number": 1,
  "created_at": "2024-11-19T10:30:00Z",
  "status": "phase-1-in-progress"
}
```

**Error Responses:**

| Status | Error Code | Message |
|--------|-----------|---------|
| 400 | VALIDATION_ERROR | Invalid phase number |
| 401 | UNAUTHORIZED | Missing or invalid token |
| 403 | INSUFFICIENT_PERMISSIONS | User doesn't have access |
| 404 | FEATURE_NOT_FOUND | Feature or artifact not found |
| 500 | INTERNAL_SERVER_ERROR | Database error |

**Example Request:**
```bash
curl -X GET "http://localhost:8000/api/features/550e8400-e29b-41d4-a716-446655440000/phases/1" \
  -H "Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."
```

---

### 2. Approve Phase

**Endpoint:** `POST /api/features/{feature_id}/phases/{phase}/approve`

**Description:** Approve the current phase and prepare for next phase

**Path Parameters:**
- `feature_id` (string, required): Feature ID
- `phase` (integer, required): Phase number (1-7)

**Query Parameters:** None

**Request Body:**
```json
{}
```

**Response (200 OK):**
```json
{
  "feature_id": "550e8400-e29b-41d4-a716-446655440000",
  "phase": 1,
  "phase_name": "Requirements",
  "status": "phase-1-approved",
  "message": "Phase 1 (Requirements) approved successfully",
  "next_phase": 2,
  "next_phase_name": "Architecture"
}
```

**Side Effects:**
- Feature status updated to `phase-X-approved`
- State machine event recorded with user ID and timestamp
- Email notification sent to feature owner
- Phase locked during processing (30s timeout)

**Error Responses:**

| Status | Error Code | Message |
|--------|-----------|---------|
| 400 | VALIDATION_ERROR | Feature is at different phase |
| 401 | UNAUTHORIZED | Missing or invalid token |
| 403 | INSUFFICIENT_PERMISSIONS | User doesn't have access |
| 404 | FEATURE_NOT_FOUND | Feature not found |
| 409 | CONFLICT | Approval already in progress |
| 500 | INTERNAL_SERVER_ERROR | Database error |

**Example Request:**
```bash
curl -X POST "http://localhost:8000/api/features/550e8400-e29b-41d4-a716-446655440000/phases/1/approve" \
  -H "Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..." \
  -H "Content-Type: application/json" \
  -d '{}'
```

**Email Notification Template:**
```
Subject: [Feature Name] Phase 1 (Requirements) Approved - Next Phase Starting

Body:
Hello [reviewer_name],

Phase 1 (Requirements) has been approved!

Feature: [feature_name]
Approved By: [approved_by]
Approval Time: [approval_time]

The next phase (Phase 2 - Architecture) will now begin. You will receive a notification when it's ready for review.

Feature Link: [feature_link]

Best regards,
AI Feature Generator System
```

---

### 3. Request Change

**Endpoint:** `POST /api/features/{feature_id}/phases/{phase}/request-change`

**Description:** Request changes to the current phase artifact with feedback

**Path Parameters:**
- `feature_id` (string, required): Feature ID
- `phase` (integer, required): Phase number (1-7)

**Query Parameters:** None

**Request Body:**
```json
{
  "feedback": "Please add more security considerations to the authentication flow"
}
```

**Response (200 OK):**
```json
{
  "feature_id": "550e8400-e29b-41d4-a716-446655440000",
  "phase": 1,
  "phase_name": "Requirements",
  "status": "phase-1-in-progress",
  "message": "Changes requested for Phase 1. Artifact can be regenerated with feedback.",
  "feedback": "Please add more security considerations to the authentication flow"
}
```

**Side Effects:**
- Feature status remains `phase-X-in-progress` (not approved)
- State machine rejection event recorded with feedback payload
- Email notification sent to feature owner with feedback
- Feedback stored for regeneration context

**Validation Rules:**
- Feedback is required (non-empty)
- Feedback max 5000 characters
- Phase must match current feature phase

**Error Responses:**

| Status | Error Code | Message |
|--------|-----------|---------|
| 400 | VALIDATION_ERROR | Feedback required / Feedback too long / Phase mismatch |
| 401 | UNAUTHORIZED | Missing or invalid token |
| 403 | INSUFFICIENT_PERMISSIONS | User doesn't have access |
| 404 | FEATURE_NOT_FOUND | Feature not found |
| 500 | INTERNAL_SERVER_ERROR | Database error |

**Example Request:**
```bash
curl -X POST "http://localhost:8000/api/features/550e8400-e29b-41d4-a716-446655440000/phases/1/request-change" \
  -H "Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..." \
  -H "Content-Type: application/json" \
  -d '{
    "feedback": "Please add more security considerations to the authentication flow"
  }'
```

**Email Notification Template:**
```
Subject: [Feature Name] Phase 1 (Requirements) - Changes Requested

Body:
Hello [reviewer_name],

Changes have been requested for Phase 1 (Requirements):

Feature: [feature_name]
Feedback:
[feedback (truncated to 500 chars)]

You can now regenerate the artifact with the feedback incorporated. Click the link below to view and regenerate:

Feature Link: [feature_link]

Best regards,
AI Feature Generator System
```

---

## Error Response Format

All error responses follow this format:

```json
{
  "error_id": "550e8400-e29b-41d4-a716-446655440000",
  "error_code": "VALIDATION_ERROR",
  "message": "Feedback is required",
  "details": {
    "field": "feedback",
    "constraint": "required"
  },
  "timestamp": "2024-11-19T10:30:00Z"
}
```

---

## Status Codes

| Code | Meaning |
|------|---------|
| 200 | Success |
| 400 | Bad Request (validation error) |
| 401 | Unauthorized (missing/invalid token) |
| 403 | Forbidden (insufficient permissions) |
| 404 | Not Found |
| 409 | Conflict (approval in progress) |
| 500 | Internal Server Error |

---

## Feature Status Values

| Status | Meaning |
|--------|---------|
| `initialized` | Feature just created |
| `phase-1-in-progress` | Phase 1 generation in progress |
| `phase-1-approved` | Phase 1 approved, ready for Phase 2 |
| `phase-2-in-progress` | Phase 2 generation in progress |
| `phase-2-approved` | Phase 2 approved, ready for Phase 3 |
| ... | (similar for phases 3-7) |
| `completed` | All phases completed |
| `failed` | Generation failed |
| `merge-failed` | PR merge failed |

---

## Phase Names

| Phase | Name |
|-------|------|
| 1 | Requirements |
| 2 | Architecture |
| 3 | Implementation |
| 4 | Test Generation |
| 5 | CI/CD Pipelines |
| 6 | Deployment |
| 7 | Monitoring & Ops |

---

## Artifact Types

| Type | Description |
|------|-------------|
| `markdown` | Markdown specification |
| `plantuml` | PlantUML diagram |
| `code` | Source code |
| `yaml` | YAML configuration |

---

## Rate Limiting

- Feature creation: 5 per minute per user
- Approval operations: No limit (but phase-locked)
- Change requests: No limit

---

## Concurrency Control

**Phase Locking:**
- Distributed Redis lock during approval
- Lock key: `feature:{feature_id}:phase-{phase}-approval`
- Timeout: 30 seconds
- Returns HTTP 409 if already locked

**Transaction Isolation:**
- SERIALIZABLE isolation level for all state updates
- Prevents race conditions
- Ensures atomic updates

---

## Email Notifications

**Approval Email:**
- Event: `phase_approved`
- Recipient: Feature owner
- Priority: High (1)
- Delivery: Async via Redis queue
- Retry: 3 attempts with exponential backoff

**Change Request Email:**
- Event: `phase_rejected`
- Recipient: Feature owner
- Priority: High (1)
- Delivery: Async via Redis queue
- Retry: 3 attempts with exponential backoff

---

## Integration Examples

### Approve Phase Flow
```
1. GET /api/features/{id}/phases/{phase}
   → Retrieve artifact for review
   
2. POST /api/features/{id}/phases/{phase}/approve
   → Approve phase
   → Email sent to owner
   → Status updated to "phase-X-approved"
   
3. Next phase automatically triggered (via n8n)
```

### Request Change Flow
```
1. GET /api/features/{id}/phases/{phase}
   → Retrieve artifact for review
   
2. POST /api/features/{id}/phases/{phase}/request-change
   → Request changes with feedback
   → Email sent to owner
   → Status remains "phase-X-in-progress"
   
3. Artifact regenerated with feedback (via n8n)
   → New version created
   → Email sent when ready for review
```

---

## Security Considerations

1. **Authentication:** JWT tokens required for all endpoints
2. **Authorization:** Feature ownership or admin role required
3. **Rate Limiting:** 5 features per minute per user
4. **Input Validation:** Feedback max 5000 characters
5. **Error Handling:** No sensitive data in error messages
6. **Logging:** All operations logged with user ID and timestamp
7. **Transactions:** SERIALIZABLE isolation prevents race conditions
8. **Locking:** Distributed locks prevent duplicate approvals

---

## Monitoring & Observability

**Metrics Tracked:**
- Approval latency
- Change request frequency
- Email delivery success rate
- Lock contention
- Error rates by type

**Logs Recorded:**
- All approvals with user ID and timestamp
- All change requests with feedback
- All errors with full context
- All email notifications queued

**Alerts Triggered:**
- Approval failures
- Email delivery failures
- Lock timeouts
- Database errors
