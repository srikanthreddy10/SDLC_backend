"""
Database initialization script
Run this to set up the database schema and apply migrations
"""

import logging
import sys
from log_config.migration_manager import MigrationManager, run_migrations, get_migration_status
from core.database import init_db

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def main():
    """Initialize database"""
    logger.info("Starting database initialization...")

    try:
        # Run migrations
        logger.info("Running database migrations...")
        if not run_migrations():
            logger.error("Failed to run migrations")
            return False

        # Get migration status
        status = get_migration_status()
        logger.info(f"Migration Status:")
        logger.info(f"  Total Available: {status['total_available']}")
        logger.info(f"  Total Applied: {status['total_applied']}")
        logger.info(f"  Pending: {len(status['pending'])}")

        if status['pending']:
            logger.warning(f"Pending migrations: {status['pending']}")

        logger.info("Database initialization completed successfully!")
        return True

    except Exception as e:
        logger.error(f"Database initialization failed: {e}", exc_info=True)
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
