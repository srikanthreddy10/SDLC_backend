# Phase Transition Locking Implementation Guide

## Overview

The Phase Transition Locking system implements Redis-based distributed locks to prevent race conditions during phase transitions and approvals. This ensures that only one phase transition or approval occurs at a time per feature, maintaining data consistency and preventing duplicate operations.

## Architecture

### Components

1. **PhaseLockManager** - Central service for managing distributed locks
2. **DistributedLock** - Redis-based lock implementation (from `clients.redis_client`)
3. **Decorators** - Function decorators for automatic lock management
4. **API Endpoints** - Lock status checking endpoints

### Lock Types

#### Phase Transition Lock
- **Key Format**: `lock:feature:{feature_id}:phase-transition`
- **Purpose**: Prevents concurrent phase transitions
- **Timeout**: 30 seconds (configurable)
- **Used By**: `PhaseTransitionManager.transition_to_next_phase()`

#### Phase Approval Lock
- **Key Format**: `lock:feature:{feature_id}:phase-{phase}:approval`
- **Purpose**: Prevents duplicate approvals of the same phase
- **Timeout**: 30 seconds (configurable)
- **Used By**: `PhaseTransitionManager.approve_phase()`

## Usage

### Basic Lock Acquisition

```python
from utils.phase_locking import PhaseLockManager

# Get a phase transition lock
lock = PhaseLockManager.get_phase_transition_lock("feature-123")

# Acquire the lock (with retry logic)
try:
    lock = PhaseLockManager.acquire_phase_transition_lock(
        "feature-123",
        timeout=30,
        wait_timeout=5,
    )
    # Perform phase transition
    # ...
finally:
    PhaseLockManager.release_lock(lock)
```

### Using Decorators

```python
from utils.phase_locking import with_phase_transition_lock, with_phase_approval_lock

@with_phase_transition_lock("feature_id")
def transition_phase(feature_id: str, db: Session):
    # Phase transition logic
    # Lock is automatically acquired and released
    pass

@with_phase_approval_lock("feature_id", "phase")
def approve_phase(feature_id: str, phase: int, db: Session):
    # Phase approval logic
    # Lock is automatically acquired and released
    pass
```

### Checking Lock Status

```python
from utils.phase_locking import PhaseLockManager

# Check transition lock status
status = PhaseLockManager.check_lock_status("feature-123")
print(f"Locked: {status['locked']}")
print(f"TTL: {status['ttl_seconds']}s")

# Check approval lock status
status = PhaseLockManager.check_lock_status("feature-123", phase=2)
print(f"Locked: {status['locked']}")
```

### API Endpoint

```bash
# Check phase transition lock status
GET /api/features/{feature_id}/lock-status

# Check phase approval lock status
GET /api/features/{feature_id}/lock-status?phase=2
```

Response:
```json
{
  "feature_id": "feature-123",
  "phase": null,
  "locked": true,
  "lock_type": "transition",
  "ttl_seconds": 25,
  "timestamp": "2024-01-15T10:30:45.123456"
}
```

## Implementation Details

### Lock Acquisition Flow

1. **Request arrives** at approval endpoint
2. **Acquire lock** with retry logic (up to 5 seconds)
3. **If lock acquired**:
   - Perform phase transition/approval
   - Update database with SERIALIZABLE isolation
   - Record state machine event
   - Commit transaction
4. **If lock not acquired**:
   - Return HTTP 409 Conflict
   - Client can retry or show "Processing..." UI
5. **Always release lock** in finally block

### Timeout Handling

- **Lock Timeout**: 30 seconds (prevents deadlocks if process crashes)
- **Acquisition Timeout**: 5 seconds (how long to wait for lock)
- **Configurable**: Both timeouts can be customized per call

### Retry Logic

```python
# Automatic retry with exponential backoff
start_time = time.time()
while time.time() - start_time < wait_timeout:
    if lock.acquire():
        return lock
    time.sleep(0.1)  # Wait 100ms before retry

# If timeout exceeded, raise ConflictError
raise ConflictError("Phase transition already in progress")
```

## Integration with State Machine

### Phase Transition

```python
# In PhaseTransitionManager.transition_to_next_phase()
lock = PhaseLockManager.acquire_phase_transition_lock(
    feature.feature_id,
    timeout=30,
    wait_timeout=5,
)

try:
    # Check if transition allowed
    # Update feature status
    # Record state event
    # Commit transaction
finally:
    PhaseLockManager.release_lock(lock)
```

### Phase Approval

```python
# In PhaseTransitionManager.approve_phase()
lock = PhaseLockManager.acquire_phase_approval_lock(
    feature.feature_id,
    feature.current_phase,
    timeout=30,
    wait_timeout=5,
)

try:
    # Check if approval allowed
    # Update feature status
    # Record approval event
    # Commit transaction
finally:
    PhaseLockManager.release_lock(lock)
```

## Frontend Integration

### Disable Buttons During Processing

```typescript
// Check lock status before showing buttons
const lockStatus = await fetch(
  `/api/features/${featureId}/lock-status?phase=${phase}`
).then(r => r.json());

if (lockStatus.locked) {
  // Show "Processing..." indicator
  // Disable Approve and Request Change buttons
  // Poll lock status every 1 second
}
```

### Lock Status Polling

```typescript
// Poll lock status while processing
const pollLockStatus = async () => {
  const status = await fetch(
    `/api/features/${featureId}/lock-status?phase=${phase}`
  ).then(r => r.json());
  
  if (!status.locked) {
    // Processing complete, refresh UI
    refreshPhaseDetails();
  } else {
    // Still processing, poll again in 1 second
    setTimeout(pollLockStatus, 1000);
  }
};
```

## Error Handling

### ConflictError (HTTP 409)

Returned when lock cannot be acquired:

```python
raise ConflictError(
    message="Phase transition already in progress. Please try again later.",
    error_code=ErrorCode.CONFLICT,
)
```

Frontend should:
1. Show error message to user
2. Disable action buttons
3. Poll lock status
4. Re-enable buttons when lock is released

### Lock Release Failures

If lock release fails:
- Lock will auto-expire after timeout (30 seconds)
- No data corruption (SERIALIZABLE transactions ensure atomicity)
- Logged as warning for monitoring

## Testing

### Unit Tests

```bash
# Run phase locking tests
pytest apps/backend/tests/unit/test_phase_locking.py -v
```

### Test Coverage

- Lock acquisition success/failure
- Lock release success/failure
- Lock timeout handling
- Decorator functionality
- Exception handling
- Lock status checking

### Integration Tests

```python
# Test concurrent approvals
def test_concurrent_approvals():
    # Simulate two approval requests arriving simultaneously
    # Verify only one succeeds
    # Verify second gets HTTP 409 Conflict
```

## Monitoring & Observability

### Logging

All lock operations are logged:

```
DEBUG: Lock acquired: lock:feature:feature-123:phase-transition
DEBUG: Lock released: lock:feature:feature-123:phase-transition
WARNING: Failed to acquire phase transition lock for feature feature-123 within 5s
ERROR: Failed to release lock: Redis connection error
```

### Metrics

Track lock-related metrics:
- Lock acquisition success rate
- Lock acquisition latency
- Lock timeout occurrences
- Concurrent lock conflicts

### Redis Monitoring

```bash
# Monitor Redis keys
redis-cli KEYS "lock:*"

# Check lock TTL
redis-cli TTL "lock:feature:feature-123:phase-transition"

# Monitor lock operations
redis-cli MONITOR
```

## Best Practices

### 1. Always Use Try-Finally

```python
lock = PhaseLockManager.acquire_phase_transition_lock(feature_id)
try:
    # Do work
finally:
    PhaseLockManager.release_lock(lock)
```

### 2. Use Decorators for Simplicity

```python
@with_phase_transition_lock("feature_id")
def transition_phase(feature_id: str):
    # Lock is automatically managed
    pass
```

### 3. Handle ConflictError in API

```python
try:
    lock = PhaseLockManager.acquire_phase_transition_lock(feature_id)
except ConflictError:
    # Return HTTP 409 to client
    raise
```

### 4. Extend Locks for Long Operations

```python
lock = PhaseLockManager.acquire_phase_transition_lock(feature_id)
try:
    # Long operation
    if operation_taking_long():
        PhaseLockManager.extend_lock(lock, additional_timeout=10)
finally:
    PhaseLockManager.release_lock(lock)
```

### 5. Monitor Lock Contention

```python
# Check if locks are frequently contested
status = PhaseLockManager.check_lock_status(feature_id)
if status["locked"]:
    logger.warning(f"Lock contention detected for {feature_id}")
```

## Troubleshooting

### Lock Stuck (Not Released)

**Symptom**: Lock remains held after operation completes

**Causes**:
- Process crashed without releasing lock
- Exception in finally block

**Solution**:
- Wait for lock timeout (30 seconds)
- Or manually delete Redis key: `redis-cli DEL lock:feature:feature-123:phase-transition`

### Lock Acquisition Timeout

**Symptom**: "Phase transition already in progress" error

**Causes**:
- Another process is transitioning the phase
- Lock is stuck (see above)

**Solution**:
- Wait and retry
- Check lock status: `GET /api/features/{feature_id}/lock-status`
- If stuck, delete Redis key

### Redis Connection Error

**Symptom**: Lock operations fail with Redis error

**Causes**:
- Redis server down
- Network connectivity issue

**Solution**:
- Check Redis connectivity: `redis-cli ping`
- Restart Redis if needed
- Check network connectivity

## Performance Considerations

### Lock Acquisition Latency

- Typical: < 10ms
- With contention: up to 5 seconds (wait_timeout)
- Configurable per call

### Redis Memory Usage

- Each lock: ~100 bytes
- With 1000 concurrent features: ~100KB
- Negligible impact

### Scalability

- Supports unlimited concurrent features
- Lock operations are O(1)
- No performance degradation with scale

## Security Considerations

### Lock Token

- Unique UUID per lock acquisition
- Prevents unauthorized lock release
- Verified via Lua script in Redis

### Lock Expiration

- Automatic expiration after timeout
- Prevents indefinite locks
- Configurable per use case

### Access Control

- Lock status endpoint requires authentication
- Only feature owner/admin can check lock status
- Prevents information leakage

## Future Enhancements

1. **Adaptive Timeouts**: Adjust timeout based on operation duration
2. **Lock Metrics**: Track lock contention and performance
3. **Distributed Tracing**: Trace lock acquisition across services
4. **Lock Queuing**: Queue requests instead of rejecting with 409
5. **Deadlock Detection**: Detect and resolve deadlocks automatically

## References

- [Redis Distributed Locks](https://redis.io/topics/distlock)
- [Redlock Algorithm](https://redis.io/topics/distlock#the-redlock-algorithm)
- [PostgreSQL SERIALIZABLE Isolation](https://www.postgresql.org/docs/current/transaction-iso.html)
- [HTTP 409 Conflict](https://developer.mozilla.org/en-US/docs/Web/HTTP/Status/409)
