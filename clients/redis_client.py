"""
Redis client and connection management
Implements connection pooling, distributed locks, and async task queue
"""

import redis
import json
import logging
import time
import uuid
from typing import Optional, Any, Dict, List
from contextlib import contextmanager
from core.config import get_settings

logger = logging.getLogger(__name__)

settings = get_settings()

# Create Redis connection pool
redis_pool = redis.ConnectionPool.from_url(
    settings.redis.url,
    decode_responses=True,
    max_connections=20,
)

# Create Redis client with connection pool
redis_client = redis.Redis(connection_pool=redis_pool)


def get_redis() -> redis.Redis:
    """
    Get Redis client instance
    Usage: redis_conn = get_redis()
    """
    return redis_client


def ping_redis() -> bool:
    """
    Test Redis connectivity
    Returns True if Redis is reachable, False otherwise
    """
    try:
        redis_client.ping()
        logger.info("Redis connection successful")
        return True
    except Exception as e:
        logger.error(f"Redis connection failed: {e}")
        return False


class DistributedLock:
    """
    Distributed lock implementation using Redis
    Supports timeout and automatic release
    """

    def __init__(self, key: str, timeout: int = 30, auto_release: bool = True):
        """
        Initialize distributed lock

        Args:
            key: Lock key (e.g., "feature:123:phase-transition")
            timeout: Lock timeout in seconds (default 30)
            auto_release: Automatically release lock on context exit (default True)
        """
        self.key = f"lock:{key}"
        self.timeout = timeout
        self.auto_release = auto_release
        self.token = str(uuid.uuid4())
        self.acquired = False

    def acquire(self) -> bool:
        """
        Acquire the lock
        Returns True if lock was acquired, False if already held by another process
        """
        try:
            # Use SET with NX (only if not exists) and EX (expiration)
            result = redis_client.set(
                self.key,
                self.token,
                nx=True,
                ex=self.timeout,
            )
            self.acquired = result is True
            if self.acquired:
                logger.debug(f"Lock acquired: {self.key}")
            else:
                logger.debug(f"Lock already held: {self.key}")
            return self.acquired
        except Exception as e:
            logger.error(f"Failed to acquire lock {self.key}: {e}")
            return False

    def release(self) -> bool:
        """
        Release the lock
        Returns True if lock was released, False if lock was not held or expired
        """
        try:
            # Use Lua script to ensure we only delete our own lock
            lua_script = """
            if redis.call("get", KEYS[1]) == ARGV[1] then
                return redis.call("del", KEYS[1])
            else
                return 0
            end
            """
            result = redis_client.eval(lua_script, 1, self.key, self.token)
            if result:
                logger.debug(f"Lock released: {self.key}")
                self.acquired = False
            else:
                logger.debug(f"Lock not held or expired: {self.key}")
            return bool(result)
        except Exception as e:
            logger.error(f"Failed to release lock {self.key}: {e}")
            return False

    def extend(self, additional_timeout: int = 10) -> bool:
        """
        Extend the lock timeout
        Returns True if lock was extended, False if lock was not held
        """
        try:
            lua_script = """
            if redis.call("get", KEYS[1]) == ARGV[1] then
                return redis.call("expire", KEYS[1], ARGV[2])
            else
                return 0
            end
            """
            result = redis_client.eval(
                lua_script,
                1,
                self.key,
                self.token,
                self.timeout + additional_timeout,
            )
            if result:
                logger.debug(f"Lock extended: {self.key}")
            return bool(result)
        except Exception as e:
            logger.error(f"Failed to extend lock {self.key}: {e}")
            return False

    @contextmanager
    def __call__(self):
        """
        Context manager for lock
        Usage: with lock(): ...
        """
        if self.acquire():
            try:
                yield self
            finally:
                if self.auto_release:
                    self.release()
        else:
            raise RuntimeError(f"Failed to acquire lock: {self.key}")

    def __enter__(self):
        """Context manager entry"""
        if not self.acquire():
            raise RuntimeError(f"Failed to acquire lock: {self.key}")
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit"""
        if self.auto_release:
            self.release()


class RedisQueue:
    """
    Redis-based task queue for async operations
    Supports task enqueueing, dequeueing, and status tracking
    """

    def __init__(self, queue_name: str = "default"):
        """
        Initialize Redis queue

        Args:
            queue_name: Name of the queue (e.g., "email", "embeddings", "webhooks")
        """
        self.queue_name = f"queue:{queue_name}"
        self.processing_key = f"processing:{queue_name}"
        self.completed_key = f"completed:{queue_name}"

    def enqueue(self, task_data: Dict[str, Any], priority: int = 0) -> str:
        """
        Enqueue a task

        Args:
            task_data: Task data as dictionary
            priority: Priority level (higher = more important, default 0)

        Returns:
            Task ID
        """
        try:
            task_id = str(uuid.uuid4())
            task = {
                "id": task_id,
                "data": task_data,
                "priority": priority,
                "created_at": time.time(),
                "status": "queued",
            }
            # Use sorted set for priority queue (score = -priority for descending order)
            redis_client.zadd(
                self.queue_name,
                {json.dumps(task): -priority},
            )
            logger.info(f"Task enqueued: {task_id} (priority: {priority})")
            return task_id
        except Exception as e:
            logger.error(f"Failed to enqueue task: {e}")
            raise

    def dequeue(self) -> Optional[Dict[str, Any]]:
        """
        Dequeue a task (highest priority first)

        Returns:
            Task data or None if queue is empty
        """
        try:
            # Get highest priority task (lowest score due to negation)
            tasks = redis_client.zrange(self.queue_name, 0, 0)
            if not tasks:
                return None

            task_json = tasks[0]
            task = json.loads(task_json)

            # Move to processing
            redis_client.zrem(self.queue_name, task_json)
            redis_client.zadd(
                self.processing_key,
                {task_json: time.time()},
            )

            logger.info(f"Task dequeued: {task['id']}")
            return task
        except Exception as e:
            logger.error(f"Failed to dequeue task: {e}")
            return None

    def mark_completed(self, task_id: str) -> bool:
        """
        Mark a task as completed

        Args:
            task_id: Task ID

        Returns:
            True if task was marked completed, False otherwise
        """
        try:
            # Find and remove from processing
            processing_tasks = redis_client.zrange(self.processing_key, 0, -1)
            for task_json in processing_tasks:
                task = json.loads(task_json)
                if task["id"] == task_id:
                    redis_client.zrem(self.processing_key, task_json)
                    # Add to completed with TTL of 24 hours
                    redis_client.zadd(
                        self.completed_key,
                        {task_json: time.time()},
                    )
                    redis_client.expire(self.completed_key, 86400)
                    logger.info(f"Task marked completed: {task_id}")
                    return True

            logger.warning(f"Task not found in processing: {task_id}")
            return False
        except Exception as e:
            logger.error(f"Failed to mark task completed: {e}")
            return False

    def mark_failed(self, task_id: str, error: str) -> bool:
        """
        Mark a task as failed

        Args:
            task_id: Task ID
            error: Error message

        Returns:
            True if task was marked failed, False otherwise
        """
        try:
            # Find and remove from processing
            processing_tasks = redis_client.zrange(self.processing_key, 0, -1)
            for task_json in processing_tasks:
                task = json.loads(task_json)
                if task["id"] == task_id:
                    redis_client.zrem(self.processing_key, task_json)
                    # Store failed task with error
                    failed_key = f"failed:{self.queue_name}"
                    task["error"] = error
                    task["status"] = "failed"
                    redis_client.zadd(
                        failed_key,
                        {json.dumps(task): time.time()},
                    )
                    redis_client.expire(failed_key, 604800)  # 7 days
                    logger.error(f"Task marked failed: {task_id} - {error}")
                    return True

            logger.warning(f"Task not found in processing: {task_id}")
            return False
        except Exception as e:
            logger.error(f"Failed to mark task failed: {e}")
            return False

    def get_queue_size(self) -> int:
        """Get number of tasks in queue"""
        try:
            return redis_client.zcard(self.queue_name)
        except Exception as e:
            logger.error(f"Failed to get queue size: {e}")
            return 0

    def get_processing_size(self) -> int:
        """Get number of tasks being processed"""
        try:
            return redis_client.zcard(self.processing_key)
        except Exception as e:
            logger.error(f"Failed to get processing size: {e}")
            return 0

    def get_completed_size(self) -> int:
        """Get number of completed tasks"""
        try:
            return redis_client.zcard(self.completed_key)
        except Exception as e:
            logger.error(f"Failed to get completed size: {e}")
            return 0

    def clear_queue(self) -> bool:
        """Clear all tasks from queue"""
        try:
            redis_client.delete(self.queue_name)
            logger.info(f"Queue cleared: {self.queue_name}")
            return True
        except Exception as e:
            logger.error(f"Failed to clear queue: {e}")
            return False


# Pre-initialized queues for common tasks
email_queue = RedisQueue("email")
embeddings_queue = RedisQueue("embeddings")
webhooks_queue = RedisQueue("webhooks")


def get_queue(queue_name: str) -> RedisQueue:
    """
    Get or create a Redis queue

    Args:
        queue_name: Name of the queue

    Returns:
        RedisQueue instance
    """
    return RedisQueue(queue_name)


def init_redis():
    """Initialize Redis connection and test connectivity"""
    try:
        if ping_redis():
            logger.info("Redis initialized successfully")
            return True
        else:
            logger.error("Redis initialization failed")
            return False
    except Exception as e:
        logger.error(f"Redis initialization error: {e}")
        return False
