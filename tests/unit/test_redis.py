"""
Tests for Redis client, distributed locks, and task queue
"""

import pytest
import time
import json
from redis_client import (
    get_redis,
    ping_redis,
    DistributedLock,
    RedisQueue,
    email_queue,
    embeddings_queue,
    webhooks_queue,
    get_queue,
)


class TestRedisConnection:
    """Test Redis connection and basic operations"""

    def test_ping_redis(self):
        """Test Redis connectivity"""
        assert ping_redis() is True

    def test_get_redis_client(self):
        """Test getting Redis client"""
        redis_client = get_redis()
        assert redis_client is not None
        assert redis_client.ping() is True

    def test_redis_set_get(self):
        """Test basic Redis set/get operations"""
        redis_client = get_redis()
        redis_client.set("test_key", "test_value")
        value = redis_client.get("test_key")
        assert value == "test_value"
        redis_client.delete("test_key")


class TestDistributedLock:
    """Test distributed lock functionality"""

    def test_lock_acquire_and_release(self):
        """Test acquiring and releasing a lock"""
        lock = DistributedLock("test_feature:123")
        
        # Acquire lock
        assert lock.acquire() is True
        assert lock.acquired is True
        
        # Release lock
        assert lock.release() is True
        assert lock.acquired is False

    def test_lock_already_held(self):
        """Test that lock cannot be acquired if already held"""
        lock1 = DistributedLock("test_feature:456")
        lock2 = DistributedLock("test_feature:456")
        
        # First lock acquires successfully
        assert lock1.acquire() is True
        
        # Second lock cannot acquire
        assert lock2.acquire() is False
        
        # Clean up
        lock1.release()

    def test_lock_timeout(self):
        """Test that lock expires after timeout"""
        lock = DistributedLock("test_feature:789", timeout=1)
        
        # Acquire lock
        assert lock.acquire() is True
        
        # Wait for timeout
        time.sleep(1.5)
        
        # Another lock should be able to acquire
        lock2 = DistributedLock("test_feature:789")
        assert lock2.acquire() is True
        
        # Clean up
        lock2.release()

    def test_lock_extend(self):
        """Test extending lock timeout"""
        lock = DistributedLock("test_feature:999", timeout=1)
        
        # Acquire lock
        assert lock.acquire() is True
        
        # Wait a bit
        time.sleep(0.5)
        
        # Extend lock
        assert lock.extend(additional_timeout=2) is True
        
        # Wait for original timeout to pass
        time.sleep(1)
        
        # Lock should still be held
        lock2 = DistributedLock("test_feature:999")
        assert lock2.acquire() is False
        
        # Clean up
        lock.release()

    def test_lock_context_manager(self):
        """Test lock as context manager"""
        lock = DistributedLock("test_feature:context")
        
        with lock:
            assert lock.acquired is True
            # Try to acquire same lock from another instance
            lock2 = DistributedLock("test_feature:context")
            assert lock2.acquire() is False
        
        # Lock should be released after context
        assert lock.acquired is False
        lock2 = DistributedLock("test_feature:context")
        assert lock2.acquire() is True
        lock2.release()

    def test_lock_context_manager_with_enter_exit(self):
        """Test lock using __enter__ and __exit__"""
        lock = DistributedLock("test_feature:enter_exit")
        
        lock.__enter__()
        assert lock.acquired is True
        lock.__exit__(None, None, None)
        assert lock.acquired is False


class TestRedisQueue:
    """Test Redis queue functionality"""

    def test_queue_enqueue_dequeue(self):
        """Test enqueueing and dequeueing tasks"""
        queue = RedisQueue("test_queue")
        queue.clear_queue()
        
        # Enqueue task
        task_data = {"feature_id": "123", "phase": 1}
        task_id = queue.enqueue(task_data)
        assert task_id is not None
        
        # Dequeue task
        task = queue.dequeue()
        assert task is not None
        assert task["id"] == task_id
        assert task["data"] == task_data
        assert task["status"] == "queued"
        
        # Clean up
        queue.clear_queue()

    def test_queue_priority(self):
        """Test task priority ordering"""
        queue = RedisQueue("test_priority_queue")
        queue.clear_queue()
        
        # Enqueue tasks with different priorities
        task_id_low = queue.enqueue({"name": "low"}, priority=1)
        task_id_high = queue.enqueue({"name": "high"}, priority=10)
        task_id_medium = queue.enqueue({"name": "medium"}, priority=5)
        
        # Dequeue should return highest priority first
        task1 = queue.dequeue()
        assert task1["id"] == task_id_high
        
        task2 = queue.dequeue()
        assert task2["id"] == task_id_medium
        
        task3 = queue.dequeue()
        assert task3["id"] == task_id_low
        
        # Clean up
        queue.clear_queue()

    def test_queue_mark_completed(self):
        """Test marking task as completed"""
        queue = RedisQueue("test_completed_queue")
        queue.clear_queue()
        
        # Enqueue and dequeue task
        task_id = queue.enqueue({"name": "test"})
        task = queue.dequeue()
        
        # Mark as completed
        assert queue.mark_completed(task_id) is True
        
        # Verify task is in completed set
        assert queue.get_completed_size() == 1
        
        # Clean up
        queue.clear_queue()

    def test_queue_mark_failed(self):
        """Test marking task as failed"""
        queue = RedisQueue("test_failed_queue")
        queue.clear_queue()
        
        # Enqueue and dequeue task
        task_id = queue.enqueue({"name": "test"})
        task = queue.dequeue()
        
        # Mark as failed
        assert queue.mark_failed(task_id, "Test error") is True
        
        # Clean up
        queue.clear_queue()

    def test_queue_sizes(self):
        """Test getting queue sizes"""
        queue = RedisQueue("test_sizes_queue")
        queue.clear_queue()
        
        # Initially empty
        assert queue.get_queue_size() == 0
        assert queue.get_processing_size() == 0
        assert queue.get_completed_size() == 0
        
        # Enqueue task
        task_id = queue.enqueue({"name": "test"})
        assert queue.get_queue_size() == 1
        
        # Dequeue task
        task = queue.dequeue()
        assert queue.get_queue_size() == 0
        assert queue.get_processing_size() == 1
        
        # Mark as completed
        queue.mark_completed(task_id)
        assert queue.get_processing_size() == 0
        assert queue.get_completed_size() == 1
        
        # Clean up
        queue.clear_queue()

    def test_queue_empty_dequeue(self):
        """Test dequeueing from empty queue"""
        queue = RedisQueue("test_empty_queue")
        queue.clear_queue()
        
        # Dequeue from empty queue
        task = queue.dequeue()
        assert task is None

    def test_predefined_queues(self):
        """Test predefined queue instances"""
        assert email_queue is not None
        assert embeddings_queue is not None
        assert webhooks_queue is not None
        
        # Test that they are different instances
        assert email_queue.queue_name != embeddings_queue.queue_name
        assert embeddings_queue.queue_name != webhooks_queue.queue_name

    def test_get_queue_function(self):
        """Test get_queue function"""
        queue1 = get_queue("custom_queue")
        queue2 = get_queue("custom_queue")
        
        # Should create new instances (not cached)
        assert queue1 is not queue2
        # But should have same queue name
        assert queue1.queue_name == queue2.queue_name


class TestQueueIntegration:
    """Integration tests for queue operations"""

    def test_email_queue_workflow(self):
        """Test complete email queue workflow"""
        email_queue.clear_queue()
        
        # Enqueue email task
        email_task = {
            "recipient": "test@example.com",
            "subject": "Test",
            "body": "Test email",
        }
        task_id = email_queue.enqueue(email_task, priority=5)
        
        # Dequeue and process
        task = email_queue.dequeue()
        assert task["data"] == email_task
        
        # Mark as completed
        assert email_queue.mark_completed(task_id) is True
        
        # Clean up
        email_queue.clear_queue()

    def test_embeddings_queue_workflow(self):
        """Test complete embeddings queue workflow"""
        embeddings_queue.clear_queue()
        
        # Enqueue embedding task
        embedding_task = {
            "feature_id": "123",
            "phase": 1,
            "artifact_id": "456",
        }
        task_id = embeddings_queue.enqueue(embedding_task)
        
        # Dequeue and process
        task = embeddings_queue.dequeue()
        assert task["data"] == embedding_task
        
        # Mark as failed
        assert embeddings_queue.mark_failed(task_id, "Embedding service error") is True
        
        # Clean up
        embeddings_queue.clear_queue()

    def test_webhooks_queue_workflow(self):
        """Test complete webhooks queue workflow"""
        webhooks_queue.clear_queue()
        
        # Enqueue webhook task
        webhook_task = {
            "event_type": "pr_created",
            "feature_id": "123",
            "phase": 1,
        }
        task_id = webhooks_queue.enqueue(webhook_task, priority=10)
        
        # Dequeue and process
        task = webhooks_queue.dequeue()
        assert task["data"] == webhook_task
        
        # Mark as completed
        assert webhooks_queue.mark_completed(task_id) is True
        
        # Clean up
        webhooks_queue.clear_queue()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
