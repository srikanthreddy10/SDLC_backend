"""
Background Worker for Artifact Embedding Ingestion
Processes embedding tasks from Redis queue asynchronously
Can be run as a separate process or integrated into the main application
"""

import logging
import time
import signal
import sys
from typing import Optional
from sqlalchemy.orm import Session

from core.database import SessionLocal
from services.artifacts.artifact_embedding_ingestion import (
    get_artifact_embedding_ingestion_service,
)

logger = logging.getLogger(__name__)


class EmbeddingWorker:
    """
    Background worker for processing artifact embedding tasks
    
    Workflow:
    1. Dequeue embedding tasks from Redis
    2. Retrieve artifact from PostgreSQL
    3. Ingest artifact into ChromaDB
    4. Mark task as completed or failed
    5. Repeat
    """

    def __init__(
        self,
        batch_size: int = 10,
        poll_interval: int = 5,
        max_retries: int = 3,
    ):
        """
        Initialize embedding worker

        Args:
            batch_size: Number of tasks to process per batch (default 10)
            poll_interval: Seconds to wait between polls (default 5)
            max_retries: Maximum retries for failed tasks (default 3)
        """
        self.batch_size = batch_size
        self.poll_interval = poll_interval
        self.max_retries = max_retries
        self.embedding_service = get_artifact_embedding_ingestion_service()
        self.running = False
        self.total_processed = 0
        self.total_succeeded = 0
        self.total_failed = 0

    def process_batch(self, db: Session) -> bool:
        """
        Process a batch of embedding tasks

        Args:
            db: Database session

        Returns:
            True if batch was processed, False if queue was empty
        """
        try:
            stats = self.embedding_service.process_embedding_queue(
                db,
                batch_size=self.batch_size,
            )

            self.total_processed += stats.get("processed", 0)
            self.total_succeeded += stats.get("succeeded", 0)
            self.total_failed += stats.get("failed", 0)

            if stats.get("processed", 0) > 0:
                logger.info(
                    "Embedding batch processed",
                    extra={
                        "processed": stats.get("processed"),
                        "succeeded": stats.get("succeeded"),
                        "failed": stats.get("failed"),
                        "queue_size": stats.get("queue_size"),
                        "total_processed": self.total_processed,
                        "total_succeeded": self.total_succeeded,
                        "total_failed": self.total_failed,
                    },
                )
                return True
            else:
                return False

        except Exception as e:
            logger.error(f"Error processing embedding batch: {e}", exc_info=True)
            return False

    def run(self) -> None:
        """
        Main worker loop
        Continuously processes embedding tasks from the queue
        """
        logger.info(
            "Starting embedding worker",
            extra={
                "batch_size": self.batch_size,
                "poll_interval": self.poll_interval,
            },
        )

        self.running = True

        # Set up signal handlers for graceful shutdown (only in main thread)
        def signal_handler(signum, frame):
            logger.info("Received shutdown signal, stopping worker...")
            self.running = False

        try:
            signal.signal(signal.SIGTERM, signal_handler)
            signal.signal(signal.SIGINT, signal_handler)
        except ValueError:
            # Signal handling not available in non-main thread (e.g., in tests)
            logger.debug("Signal handling not available in current thread")

        try:
            while self.running:
                db = SessionLocal()
                try:
                    # Process a batch of tasks
                    has_tasks = self.process_batch(db)

                    # If no tasks, wait before polling again
                    if not has_tasks:
                        time.sleep(self.poll_interval)

                finally:
                    db.close()

        except KeyboardInterrupt:
            logger.info("Worker interrupted by user")
        except Exception as e:
            logger.error(f"Unexpected error in worker loop: {e}", exc_info=True)
        finally:
            self.running = False
            logger.info(
                "Embedding worker stopped",
                extra={
                    "total_processed": self.total_processed,
                    "total_succeeded": self.total_succeeded,
                    "total_failed": self.total_failed,
                },
            )

    def stop(self) -> None:
        """Stop the worker"""
        logger.info("Stopping embedding worker...")
        self.running = False

    def get_stats(self) -> dict:
        """Get worker statistics"""
        return {
            "total_processed": self.total_processed,
            "total_succeeded": self.total_succeeded,
            "total_failed": self.total_failed,
            "running": self.running,
        }


def run_embedding_worker(
    batch_size: int = 10,
    poll_interval: int = 5,
) -> None:
    """
    Run the embedding worker as a standalone process

    This function is the entry point for running the worker as a separate process.
    It can be called from a script or scheduled job.

    Args:
        batch_size: Number of tasks to process per batch
        poll_interval: Seconds to wait between polls
    """
    logger.info("Initializing embedding worker process...")

    worker = EmbeddingWorker(
        batch_size=batch_size,
        poll_interval=poll_interval,
    )

    try:
        worker.run()
    except Exception as e:
        logger.error(f"Worker process failed: {e}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    """
    Run embedding worker as standalone process
    
    Usage:
        python embedding_worker.py [batch_size] [poll_interval]
    
    Example:
        python embedding_worker.py 10 5
    """
    import sys

    batch_size = int(sys.argv[1]) if len(sys.argv) > 1 else 10
    poll_interval = int(sys.argv[2]) if len(sys.argv) > 2 else 5

    run_embedding_worker(batch_size=batch_size, poll_interval=poll_interval)
