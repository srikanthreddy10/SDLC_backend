"""
Database migration manager
Handles running SQL migrations and tracking migration state
"""

import os
import logging
from datetime import datetime
from sqlalchemy import text, create_engine
from core.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class MigrationManager:
    """Manages database migrations"""

    def __init__(self):
        self.migrations_dir = os.path.join(os.path.dirname(__file__), "migrations")
        self.engine = create_engine(settings.database.url)

    def get_applied_migrations(self):
        """Get list of already applied migrations"""
        try:
            with self.engine.connect() as conn:
                result = conn.execute(text(
                    "SELECT migration_name FROM schema_migrations ORDER BY applied_at"
                ))
                return [row[0] for row in result]
        except Exception as e:
            logger.debug(f"Schema migrations table doesn't exist yet: {e}")
            return []

    def create_migrations_table(self):
        """Create the schema_migrations tracking table"""
        with self.engine.connect() as conn:
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    id SERIAL PRIMARY KEY,
                    migration_name VARCHAR(255) NOT NULL UNIQUE,
                    applied_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
            """))
            conn.commit()
            logger.info("Schema migrations table created")

    def get_migration_files(self):
        """Get all migration files sorted by name"""
        if not os.path.exists(self.migrations_dir):
            logger.warning(f"Migrations directory not found: {self.migrations_dir}")
            return []

        files = [f for f in os.listdir(self.migrations_dir) if f.endswith(".sql")]
        return sorted(files)

    def run_migration(self, migration_file):
        """Run a single migration file"""
        migration_path = os.path.join(self.migrations_dir, migration_file)

        try:
            with open(migration_path, "r") as f:
                sql_content = f.read()

            with self.engine.connect() as conn:
                # Split by semicolon and execute each statement
                statements = [s.strip() for s in sql_content.split(";") if s.strip()]
                for statement in statements:
                    conn.execute(text(statement))

                # Record migration
                conn.execute(text(
                    "INSERT INTO schema_migrations (migration_name) VALUES (:name)"
                ), {"name": migration_file})
                conn.commit()

            logger.info(f"Applied migration: {migration_file}")
            return True
        except Exception as e:
            logger.error(f"Failed to apply migration {migration_file}: {e}")
            return False

    def run_pending_migrations(self):
        """Run all pending migrations"""
        self.create_migrations_table()

        applied = self.get_applied_migrations()
        available = self.get_migration_files()

        pending = [m for m in available if m not in applied]

        if not pending:
            logger.info("No pending migrations")
            return True

        logger.info(f"Found {len(pending)} pending migrations")

        for migration in pending:
            if not self.run_migration(migration):
                logger.error(f"Migration failed: {migration}")
                return False

        logger.info("All migrations applied successfully")
        return True

    def rollback_migration(self, migration_file):
        """
        Rollback a migration (note: this requires a rollback SQL file)
        Rollback files should be named: 001_initial_schema.rollback.sql
        """
        rollback_file = migration_file.replace(".sql", ".rollback.sql")
        rollback_path = os.path.join(self.migrations_dir, rollback_file)

        if not os.path.exists(rollback_path):
            logger.error(f"Rollback file not found: {rollback_file}")
            return False

        try:
            with open(rollback_path, "r") as f:
                sql_content = f.read()

            with self.engine.connect() as conn:
                statements = [s.strip() for s in sql_content.split(";") if s.strip()]
                for statement in statements:
                    conn.execute(text(statement))

                # Remove migration record
                conn.execute(text(
                    "DELETE FROM schema_migrations WHERE migration_name = :name"
                ), {"name": migration_file})
                conn.commit()

            logger.info(f"Rolled back migration: {migration_file}")
            return True
        except Exception as e:
            logger.error(f"Failed to rollback migration {migration_file}: {e}")
            return False

    def get_migration_status(self):
        """Get status of all migrations"""
        self.create_migrations_table()

        applied = self.get_applied_migrations()
        available = self.get_migration_files()

        status = {
            "applied": applied,
            "pending": [m for m in available if m not in applied],
            "total_available": len(available),
            "total_applied": len(applied),
        }

        return status


def run_migrations():
    """Convenience function to run all pending migrations"""
    manager = MigrationManager()
    return manager.run_pending_migrations()


def get_migration_status():
    """Convenience function to get migration status"""
    manager = MigrationManager()
    return manager.get_migration_status()


if __name__ == "__main__":
    # Run migrations when script is executed directly
    logging.basicConfig(level=logging.INFO)
    success = run_migrations()
    status = get_migration_status()
    print("\nMigration Status:")
    print(f"  Total Available: {status['total_available']}")
    print(f"  Total Applied: {status['total_applied']}")
    print(f"  Pending: {len(status['pending'])}")
    if status['pending']:
        print(f"  Pending Migrations: {status['pending']}")
    exit(0 if success else 1)
