# Phase Locking - Quick Reference

## Quick Start

### Import
```python
from utils.phase_locking import PhaseLockManager, with_phase_transition_lock, with_phase_approval_lock
```

### Basic Usage
```python
# Acquire lock
lock = PhaseLockManager.acquire_phase_transition_lock("feature-123")
try:
    # Do work
    pass
finally:
    PhaseLockManager.release_lock(lock)
```

### Using Decorators (Recommended)
```python
@with_phase_transition_lock("feature_id")
def transition_phase(feature_id: str):
    # Lock is automatically managed
    pass

@with_phase_approval_lock("feature_id", "phase")
def approve_phase(feature_id: str, phase: int):
    # Lock is automatically managed
    pass
```

## Lock Types

| Type | Key Format | Purpose | Timeout |
|------|-----------|---------|---------|
| Transition | `lock:feature:{id}:phase-transition` | Prevent concurrent transitions | 30s |
| Approval | `lock:feature:{id}:phase-{n}:approval` | Prevent duplicate approvals | 30s |

## API Endpoints

### Check Lock Status
```bash
GET /api/features/{feature_id}/lock-status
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

## Error Handling

### ConflictError (HTTP 409)
```python
try:
    lock = PhaseLockManager.acquire_phase_transition_lock(feature_id)
except ConflictError:
    # Phase transition already in progress
    # Return HTTP 409 to client
    raise
```

## Common Patterns

### Pattern 1: Simple Lock Acquisition
```python
lock = PhaseLockManager.acquire_phase_transition_lock(feature_id)
try:
    # Do work
finally:
    PhaseLockManager.release_lock(lock)
```

### Pattern 2: With Custom Timeout
```python
lock = PhaseLockManager.acquire_phase_transition_lock(
    feature_id,
    timeout=60,  # 60 second lock timeout
    wait_timeout=10,  # Wait up to 10 seconds for lock
)
```

### Pattern 3: Extend Lock for Long Operations
```python
lock = PhaseLockManager.acquire_phase_transition_lock(feature_id)
try:
    # Long operation
    if operation_taking_long():
        PhaseLockManager.extend_lock(lock, additional_timeout=10)
finally:
    PhaseLockManager.release_lock(lock)
```

### Pattern 4: Check Lock Status
```python
status = PhaseLockManager.check_lock_status(feature_id)
if status["locked"]:
    print(f"Locked for {status['ttl_seconds']}s more")
```

## Frontend Integration

### Show Processing Indicator
```typescript
const response = await fetch(`/api/features/${featureId}/lock-status`);
const status = await response.json();

if (status.locked) {
  // Show "Processing..." indicator
  // Disable buttons
}
```

### Poll Lock Status
```typescript
const pollLockStatus = async () => {
  const response = await fetch(`/api/features/${featureId}/lock-status`);
  const status = await response.json();
  
  if (!status.locked) {
    // Processing complete
    refreshUI();
  } else {
    // Still processing, poll again
    setTimeout(pollLockStatus, 1000);
  }
};
```

## Troubleshooting

### Lock Stuck
```bash
# Check lock status
redis-cli GET "lock:feature:feature-123:phase-transition"

# Delete stuck lock (if necessary)
redis-cli DEL "lock:feature:feature-123:phase-transition"
```

### Lock Acquisition Timeout
- Wait 5 seconds and retry
- Check lock status: `GET /api/features/{feature_id}/lock-status`
- If stuck, delete Redis key

### Redis Connection Error
```bash
# Test Redis connectivity
redis-cli ping

# Check Redis status
redis-cli INFO
```

## Testing

### Run Tests
```bash
pytest apps/backend/tests/unit/test_phase_locking.py -v
```

### Test Lock Behavior
```python
def test_lock_acquisition():
    lock = PhaseLockManager.acquire_phase_transition_lock("feature-123")
    assert lock is not None
    PhaseLockManager.release_lock(lock)
```

## Monitoring

### Redis Commands
```bash
# List all locks
redis-cli KEYS "lock:*"

# Check lock TTL
redis-cli TTL "lock:feature:feature-123:phase-transition"

# Monitor lock operations
redis-cli MONITOR
```

### Logging
```
DEBUG: Lock acquired: lock:feature:feature-123:phase-transition
DEBUG: Lock released: lock:feature:feature-123:phase-transition
WARNING: Failed to acquire phase transition lock for feature feature-123 within 5s
ERROR: Failed to release lock: Redis connection error
```

## Performance

| Metric | Value |
|--------|-------|
| Lock Acquisition Latency | < 10ms (typical) |
| Lock Acquisition Timeout | 5 seconds |
| Lock Timeout | 30 seconds |
| Redis Memory per Lock | ~100 bytes |
| Scalability | Unlimited concurrent features |

## Best Practices

1. ✅ Always use try-finally to release locks
2. ✅ Use decorators for simplicity
3. ✅ Handle ConflictError in API endpoints
4. ✅ Extend locks for long operations
5. ✅ Monitor lock contention
6. ✅ Log lock operations for debugging
7. ✅ Use SERIALIZABLE transactions with locks
8. ✅ Test lock behavior in unit tests

## References

- [Full Documentation](./PHASE_LOCKING_GUIDE.md)
- [Implementation Summary](./TASK_62_IMPLEMENTATION_SUMMARY.md)
- [Redis Distributed Locks](https://redis.io/topics/distlock)
- [PostgreSQL SERIALIZABLE Isolation](https://www.postgresql.org/docs/current/transaction-iso.html)
