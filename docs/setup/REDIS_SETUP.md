# Redis Configuration and Setup

## Overview

This document describes the Redis implementation for the AI Feature Generator backend, including connection pooling, distributed locks, and async task queues.

## Components

### 1. Redis Client (`redis_client.py`)

The main Redis module provides:

#### Connection Management
- **Connection Pool**: Configured with max 20 connections for efficient resource usage
- **Health Check**: `ping_redis()` function to verify Redis connectivity
- **Client Access**: `get_redis()` function to get the Redis client instance

```python
from redis_client import get_redis, ping_redis

# Get Redis client
redis_client = get_redis()

# Check connectivity
if ping_redis():
    print("Redis is connected")
```

#### Distributed Locks

The `DistributedLock` class provides distributed locking with timeout and automatic release:

**Features:**
- Atomic lock acquisition using Redis SET with NX (only if not exists)
- Automatic expiration to prevent deadlocks
- Lua script-based release to ensure only the lock holder can release
- Lock extension capability
- Context manager support

**Usage:**

```python
from redis_client import DistributedLock

# Basic usage
lock = DistributedLock("feature:123:phase-transition", timeout=30)
if lock.acquire():
    try:
        # Critical section
        pass
    finally:
        lock.release()

# Context manager usage (recommended)
lock = DistributedLock("feature:123:phase-transition")
with lock:
    # Critical section - lock is automatically released on exit
    pass

# Extend lock timeout
lock.extend(additional_timeout=10)
```

**Lock Methods:**
- `acquire()`: Acquire the lock (returns True if successful)
- `release()`: Release the lock (returns True if successful)
- `extend(additional_timeout)`: Extend lock timeout
- Context manager support: `with lock:` or `lock.__enter__()` / `lock.__exit__()`

#### Redis Queue

The `RedisQueue` class provides a priority-based task queue for async operations:

**Features:**
- Priority-based task ordering (higher priority = processed first)
- Task status tracking (queued, processing, completed, failed)
- Automatic task expiration for completed/failed tasks
- Support for multiple queue types

**Usage:**

```python
from redis_client import RedisQueue, email_queue, embeddings_queue, webhooks_queue

# Use predefined queues
email_queue.enqueue({"recipient": "user@example.com", "subject": "Test"}, priority=5)
task = email_queue.dequeue()
email_queue.mark_completed(task["id"])

# Create custom queue
custom_queue = RedisQueue("custom_tasks")
task_id = custom_queue.enqueue({"data": "value"}, priority=1)
```

**Queue Methods:**
- `enqueue(task_data, priority=0)`: Add task to queue (returns task ID)
- `dequeue()`: Get highest priority task (returns task dict or None)
- `mark_completed(task_id)`: Mark task as completed
- `mark_failed(task_id, error)`: Mark task as failed with error message
- `get_queue_size()`: Get number of queued tasks
- `get_processing_size()`: Get number of tasks being processed
- `get_completed_size()`: Get number of completed tasks
- `clear_queue()`: Clear all tasks from queue

**Predefined Queues:**
- `email_queue`: For email notifications
- `embeddings_queue`: For embedding generation tasks
- `webhooks_queue`: For webhook delivery tasks

### 2. Configuration

Redis configuration is managed in `config.py`:

```python
class RedisSettings(BaseSettings):
    """Redis configuration"""
    url: str = Field(default="redis://redis:6379/0", alias="REDIS_URL")
```

**Environment Variables:**
- `REDIS_URL`: Redis connection URL (default: `redis://redis:6379/0`)

### 3. Integration with FastAPI

Redis is initialized in `main.py`:

```python
from redis_client import init_redis

# Initialize Redis on startup
if init_redis():
    logger.info("Redis initialized successfully")
```

**Health Check Endpoints:**
- `GET /health/redis`: Check Redis connectivity

### 4. Docker Compose Setup

Redis service is configured in `docker-compose.yml`:

```yaml
redis:
  image: redis:7-alpine
  container_name: ai-feature-gen-redis
  ports:
    - "6379:6379"
  volumes:
    - redis_data:/data
  healthcheck:
    test: ["CMD", "redis-cli", "ping"]
    interval: 10s
    timeout: 5s
    retries: 5
```

## Testing

Comprehensive tests are provided in `test_redis.py`:

**Test Classes:**
- `TestRedisConnection`: Basic Redis operations
- `TestDistributedLock`: Lock acquisition, release, timeout, extension
- `TestRedisQueue`: Queue operations, priority ordering, task status
- `TestQueueIntegration`: End-to-end queue workflows

**Running Tests:**

```bash
# With Docker Compose
docker compose up -d redis
python -m pytest apps/backend/test_redis.py -v

# Or run specific test class
python -m pytest apps/backend/test_redis.py::TestDistributedLock -v
```

## Requirements Mapping

This implementation satisfies the following requirements:

- **Requirement 18.4**: Redis client configured in FastAPI with connection pooling
- **Requirement 15.4**: Distributed locks with acquire, release, and timeout support; Redis queue for async tasks (email, embeddings, webhooks)

## Usage Examples

### Example 1: Phase Transition Lock

```python
from redis_client import DistributedLock

async def transition_phase(feature_id: str, new_phase: int):
    lock = DistributedLock(f"feature:{feature_id}:phase-transition", timeout=60)
    
    with lock:
        # Ensure only one phase transition at a time
        current_phase = get_current_phase(feature_id)
        if current_phase == new_phase - 1:
            update_phase(feature_id, new_phase)
```

### Example 2: Email Queue Processing

```python
from redis_client import email_queue

# Enqueue email
email_queue.enqueue({
    "recipient": "user@example.com",
    "subject": "Feature Generated",
    "body": "Your feature has been generated"
}, priority=5)

# Process queue (in background worker)
while True:
    task = email_queue.dequeue()
    if task:
        try:
            send_email(task["data"])
            email_queue.mark_completed(task["id"])
        except Exception as e:
            email_queue.mark_failed(task["id"], str(e))
```

### Example 3: Embeddings Queue

```python
from redis_client import embeddings_queue

# Enqueue embedding task
embeddings_queue.enqueue({
    "feature_id": "123",
    "phase": 1,
    "artifact_id": "456"
}, priority=10)

# Process in background
task = embeddings_queue.dequeue()
if task:
    embeddings = generate_embeddings(task["data"])
    embeddings_queue.mark_completed(task["id"])
```

## Performance Considerations

1. **Connection Pooling**: Max 20 connections to prevent resource exhaustion
2. **Lock Timeout**: Default 30 seconds to prevent deadlocks
3. **Task Expiration**: Completed tasks expire after 24 hours, failed tasks after 7 days
4. **Priority Queue**: Uses Redis sorted sets for O(log N) operations
5. **Lua Scripts**: Atomic operations for lock release to prevent race conditions

## Troubleshooting

### Redis Connection Failed
- Verify Redis service is running: `docker compose ps redis`
- Check Redis URL in `.env`: `REDIS_URL=redis://redis:6379/0`
- Test connectivity: `redis-cli ping`

### Lock Timeout Issues
- Increase timeout if operations take longer: `DistributedLock(key, timeout=60)`
- Use `lock.extend()` to extend timeout during long operations

### Queue Processing Stalled
- Check queue size: `queue.get_queue_size()`
- Check processing size: `queue.get_processing_size()`
- Clear stuck tasks: `queue.clear_queue()`

## Future Enhancements

1. Task retry logic with exponential backoff
2. Dead letter queue for permanently failed tasks
3. Task result caching
4. Queue monitoring and metrics
5. Task timeout handling
