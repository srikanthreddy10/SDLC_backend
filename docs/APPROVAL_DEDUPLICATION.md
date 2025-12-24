# Approval Deduplication Implementation

## Overview

Task 63 implements approval deduplication to prevent duplicate phase approvals when multiple requests arrive simultaneously. This is critical for maintaining data consistency and preventing race conditions in the feature generation workflow.

## Requirements (Task 63)

- Create phase locking during approval processing
- Implement HTTP 409 conflict response for duplicate approvals
- Create UI button disabling during processing

## Implementation Details

### 1. Backend: Phase Approval Locking

**Location:** `apps/backend/utils/phase_locking.py`

The `PhaseLockManager` class provides distributed lock management for phase approvals:

```python
# Get approval lock for a specific phase
lock = PhaseLockManager.get_phase_approval_lock(
    feature_id="feature-123",
    phase=1,
    timeout=30  # Lock timeout in seconds
)

# Acquire lock with retry logic
lock = PhaseLockManager.acquire_phase_approval_lock(
    feature_id="feature-123",
    phase=1,
    timeout=30,
    wait_timeout=5  # How long to wait for lock acquisition
)

# Release lock
PhaseLockManager.release_lock(lock)
```

**Lock Key Format:**
```
lock:feature:{feature_id}:phase-{phase}:approval
```

**Lock Behavior:**
- Each feature-phase combination has a unique lock
- Lock timeout: 30 seconds (configurable)
- Lock acquisition timeout: 5 seconds (configurable)
- If lock cannot be acquired within wait_timeout, raises `ConflictError` with HTTP 409

### 2. Backend: Phase Approval with Locking

**Location:** `apps/backend/utils/state_machine.py`

The `PhaseTransitionManager.approve_phase()` method implements approval with automatic locking:

```python
def approve_phase(
    db: Session,
    feature: Feature,
    user_id: Optional[str] = None,
) -> bool:
    """
    Approve current phase with distributed lock
    
    Raises:
        ConflictError: If phase approval is already in progress (HTTP 409)
    """
    # Acquire distributed lock for phase approval
    lock = PhaseLockManager.acquire_phase_approval_lock(
        feature.feature_id,
        feature.current_phase,
        timeout=30,
        wait_timeout=5,
    )

    try:
        # Validate and update feature status
        # Record state machine event
        # Commit transaction
        return True
    finally:
        # Always release the lock
        PhaseLockManager.release_lock(lock)
```

**Key Features:**
- Automatic lock acquisition before approval
- Automatic lock release in finally block (even on error)
- SERIALIZABLE transaction isolation level for atomicity
- State machine event recording for audit trail

### 3. Backend: API Endpoint

**Location:** `apps/backend/api/routes/review_routes.py`

The `POST /api/features/{feature_id}/phases/{phase}/approve` endpoint:

```python
@router.post("/{feature_id}/phases/{phase}/approve", response_model=ApprovalResponse)
async def approve_phase(
    feature_id: str,
    phase: int,
    request: ApprovalRequest = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Approve current phase and prepare for next phase
    
    Returns:
        ApprovalResponse with next phase information
        
    Raises:
        ConflictError: If approval is already in progress (HTTP 409)
    """
    # ... validation ...
    
    # Approve phase (with automatic locking)
    PhaseTransitionManager.approve_phase(
        db=db,
        feature=feature,
        user_id=current_user.user_id,
    )
    
    # ... send notifications ...
    # ... trigger n8n orchestration ...
```

**HTTP Responses:**
- **200 OK**: Approval successful
- **409 Conflict**: Approval already in progress (duplicate request)
- **400 Bad Request**: Invalid phase or feature
- **403 Forbidden**: Insufficient permissions
- **404 Not Found**: Feature not found
- **500 Internal Server Error**: Server error

### 4. Error Handling

**Location:** `apps/backend/errors/error_handler.py`

The `ConflictError` class returns HTTP 409:

```python
class ConflictError(APIError):
    """Conflict error (409)"""
    
    def __init__(
        self,
        message: str = "Resource conflict",
        error_code: ErrorCode = ErrorCode.CONFLICT,
        details: Optional[Dict[str, Any]] = None,
        error_id: Optional[str] = None,
        status_code: int = 409,
    ):
        super().__init__(
            error_code=error_code,
            message=message,
            status_code=status_code,
            details=details,
            error_id=error_id,
        )
```

**Error Response Format:**
```json
{
  "error_id": "err_12345",
  "error_code": "CONFLICT",
  "message": "Phase approval already in progress. Please try again later.",
  "details": {
    "feature_id": "feature-123",
    "phase": 1,
    "lock_key": "lock:feature:feature-123:phase-1:approval"
  },
  "timestamp": "2024-01-15T10:30:00Z"
}
```

### 5. Frontend: UI Button Disabling

**Location:** `apps/frontend/src/components/PhaseDetail.tsx`

The PhaseDetail component disables buttons during approval processing:

```typescript
// State for tracking approval status
const { isApproving, isRegenerating } = useSelector(
  (state: RootState) => state.phases
);

// Determine if phase is locked
const isPhaseProcessing = isApproving || isRegenerating;

// Disable buttons during processing
<button
  className="btn btn-approve"
  onClick={handleApproveClick}
  disabled={isPhaseProcessing}
  title={isPhaseProcessing ? 'Phase is locked during processing' : 'Approve this phase'}
>
  {isApproving ? (
    <>
      <span className="spinner-inline"></span>
      Approving...
    </>
  ) : (
    'Approve'
  )}
</button>

<button
  className="btn btn-request-change"
  onClick={() => setShowFeedbackForm(!showFeedbackForm)}
  disabled={isPhaseProcessing}
  title={isPhaseProcessing ? 'Phase is locked during processing' : 'Request changes'}
>
  Request Change
</button>
```

**UI Features:**
- Buttons disabled during approval processing
- Loading spinner shown while approving
- "Processing..." indicator in header
- Phase locked banner displayed
- Back button disabled during processing

### 6. Lock Status Endpoint

**Location:** `apps/backend/api/routes/review_routes.py`

The `GET /api/features/{feature_id}/lock-status` endpoint allows the UI to check lock status:

```python
@router.get("/{feature_id}/lock-status", response_model=LockStatusResponse)
async def get_lock_status(
    feature_id: str,
    phase: Optional[int] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Check if a phase transition or approval lock is currently held
    
    Returns:
        LockStatusResponse with lock information
    """
    # Check lock status
    if phase is not None:
        lock_status = PhaseLockManager.check_lock_status(feature_id, phase)
        lock_type = "approval"
    else:
        lock_status = PhaseLockManager.check_lock_status(feature_id)
        lock_type = "transition"

    return LockStatusResponse(
        feature_id=feature_id,
        phase=phase,
        locked=lock_status.get("locked", False),
        lock_type=lock_type,
        ttl_seconds=lock_status.get("ttl_seconds"),
        timestamp=lock_status.get("timestamp"),
    )
```

## Flow Diagram

### Successful Approval Flow

```
User clicks "Approve" button
    ↓
UI disables buttons, shows "Approving..." spinner
    ↓
POST /api/features/{feature_id}/phases/{phase}/approve
    ↓
Backend acquires approval lock
    ↓
Lock acquired successfully
    ↓
Validate feature status
    ↓
Update feature status to "phase-X-approved"
    ↓
Record state machine event
    ↓
Commit transaction
    ↓
Release approval lock
    ↓
Send approval notification email
    ↓
Trigger n8n orchestration for next phase
    ↓
Return HTTP 200 with next phase info
    ↓
UI enables buttons, navigates to dashboard
```

### Duplicate Approval Flow (HTTP 409)

```
User clicks "Approve" button (first request)
    ↓
UI disables buttons, shows "Approving..." spinner
    ↓
POST /api/features/{feature_id}/phases/{phase}/approve (Request 1)
    ↓
Backend acquires approval lock (SUCCESS)
    ↓
Processing approval...
    ↓
User clicks "Approve" button again (second request)
    ↓
POST /api/features/{feature_id}/phases/{phase}/approve (Request 2)
    ↓
Backend tries to acquire approval lock (FAILS - already held)
    ↓
Raise ConflictError with HTTP 409
    ↓
Return error response
    ↓
UI shows error message: "Phase approval already in progress. Please try again later."
    ↓
Buttons remain disabled until first request completes
```

## Testing

### Unit Tests

**Location:** `apps/backend/tests/unit/test_approval_deduplication.py`

Tests cover:
- Lock acquisition and release
- Lock timeout handling
- Concurrent approval prevention
- Lock key format and uniqueness
- Error handling and recovery

### Integration Tests

**Location:** `apps/backend/tests/unit/test_approval_deduplication_integration.py`

Tests cover:
- Complete approval flow with locking
- HTTP 409 response for concurrent approvals
- Lock release on error
- Multiple phases and features
- Error message clarity

### Running Tests

```bash
# Activate virtual environment
source .venv/Scripts/activate

# Run approval deduplication tests
pytest apps/backend/tests/unit/test_approval_deduplication.py -v
pytest apps/backend/tests/unit/test_approval_deduplication_integration.py -v

# Run all tests
pytest apps/backend/tests/unit/ -v
```

## Configuration

### Lock Timeout

Default: 30 seconds

Configure in `PhaseLockManager`:
```python
DEFAULT_LOCK_TIMEOUT = 30  # seconds
```

### Lock Acquisition Timeout

Default: 5 seconds

Configure in `PhaseLockManager`:
```python
LOCK_ACQUISITION_TIMEOUT = 5  # seconds
```

### Redis Configuration

Locks are stored in Redis with TTL:
```python
# Lock key format
lock_key = f"lock:feature:{feature_id}:phase-{phase}:approval"

# Lock value (token)
lock_value = unique_token

# TTL (time-to-live)
ttl = timeout_seconds
```

## Monitoring & Observability

### Logging

All lock operations are logged:
```
INFO: Phase approval lock acquired for feature feature-123, phase 1
WARNING: Failed to acquire phase approval lock for feature feature-123, phase 1 within 5s
INFO: Lock released: lock:feature:feature-123:phase-1:approval
ERROR: Failed to release lock: Redis connection error
```

### Metrics

Track lock-related metrics:
- Lock acquisition success rate
- Lock acquisition latency
- Lock timeout rate
- Concurrent approval attempts

### Alerts

Alert on:
- Lock acquisition timeout (potential deadlock)
- Lock release failure (potential resource leak)
- High concurrent approval attempt rate

## Troubleshooting

### Issue: "Phase approval already in progress" Error

**Cause:** Another approval request is being processed

**Solution:**
1. Wait for the current approval to complete (typically < 30 seconds)
2. Check backend logs for errors
3. If stuck, restart the backend service

### Issue: Lock Timeout

**Cause:** Approval processing took longer than lock timeout

**Solution:**
1. Increase `DEFAULT_LOCK_TIMEOUT` in `PhaseLockManager`
2. Check backend performance and optimize if needed
3. Check Redis connectivity

### Issue: Lock Not Released

**Cause:** Backend crashed or Redis connection lost

**Solution:**
1. Lock will auto-expire after timeout (30 seconds)
2. Restart backend service if needed
3. Check Redis connectivity

## Related Requirements

- **Requirement 18.2**: Prevent accidental double-approvals
- **Requirement 18.3**: Return HTTP 409 for duplicate submissions
- **Requirement 18.4**: Use distributed locks for phase transitions
- **Requirement 18.5**: Display "Processing..." indicator in UI

## Related Tasks

- **Task 62**: Implement phase transition locking (completed)
- **Task 63**: Implement approval deduplication (this task)
- **Task 64**: Implement LLM rate limit handling

## References

- [Phase Locking Implementation](./PHASE_LOCKING.md)
- [State Machine Implementation](./STATE_MACHINE.md)
- [Error Handling](./ERROR_HANDLING.md)
- [Redis Configuration](./REDIS_CONFIGURATION.md)

