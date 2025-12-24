"""
Tests for database schema and models
Verifies that all tables are created correctly with proper indexes and constraints
"""

import pytest
from sqlalchemy import inspect, text
from database import engine, SessionLocal
from models import (
    Base, User, Feature, StateEvent, ArtifactVersion,
    IdempotencyKey, PromptVersion, PolicyViolation
)
from migration_manager import MigrationManager


class TestDatabaseSchema:
    """Test database schema creation and structure"""

    def test_all_tables_exist(self):
        """Verify all required tables exist"""
        inspector = inspect(engine)
        tables = inspector.get_table_names()

        required_tables = [
            'users',
            'features',
            'state_events',
            'artifact_versions',
            'idempotency_keys',
            'prompt_versions',
            'policy_violations',
            'schema_migrations'
        ]

        for table in required_tables:
            assert table in tables, f"Table {table} not found in database"

    def test_users_table_structure(self):
        """Verify users table has correct columns"""
        inspector = inspect(engine)
        columns = {col['name']: col for col in inspector.get_columns('users')}

        required_columns = {
            'user_id': 'VARCHAR',
            'github_username': 'VARCHAR',
            'email': 'VARCHAR',
            'password_hash': 'VARCHAR',
            'roles': 'JSON',
            'created_at': 'TIMESTAMP',
            'updated_at': 'TIMESTAMP',
            'is_active': 'BOOLEAN',
        }

        for col_name, col_type in required_columns.items():
            assert col_name in columns, f"Column {col_name} not found in users table"

    def test_features_table_structure(self):
        """Verify features table has correct columns"""
        inspector = inspect(engine)
        columns = {col['name']: col for col in inspector.get_columns('features')}

        required_columns = [
            'feature_id', 'name', 'description', 'current_phase', 'status',
            'owner_id', 'created_at', 'updated_at', 'due_date', 'is_deleted', 'deleted_at'
        ]

        for col_name in required_columns:
            assert col_name in columns, f"Column {col_name} not found in features table"

    def test_state_events_table_structure(self):
        """Verify state_events table has correct columns"""
        inspector = inspect(engine)
        columns = {col['name']: col for col in inspector.get_columns('state_events')}

        required_columns = [
            'event_id', 'feature_id', 'phase', 'event_type', 'timestamp', 'user_id', 'payload'
        ]

        for col_name in required_columns:
            assert col_name in columns, f"Column {col_name} not found in state_events table"

    def test_artifact_versions_table_structure(self):
        """Verify artifact_versions table has correct columns"""
        inspector = inspect(engine)
        columns = {col['name']: col for col in inspector.get_columns('artifact_versions')}

        required_columns = [
            'version_id', 'feature_id', 'phase', 'artifact_content', 'artifact_type',
            'version_number', 'created_at', 'regeneration_reason'
        ]

        for col_name in required_columns:
            assert col_name in columns, f"Column {col_name} not found in artifact_versions table"

    def test_idempotency_keys_table_structure(self):
        """Verify idempotency_keys table has correct columns"""
        inspector = inspect(engine)
        columns = {col['name']: col for col in inspector.get_columns('idempotency_keys')}

        required_columns = ['key', 'status', 'result', 'created_at', 'ttl_expires_at']

        for col_name in required_columns:
            assert col_name in columns, f"Column {col_name} not found in idempotency_keys table"

    def test_prompt_versions_table_structure(self):
        """Verify prompt_versions table has correct columns"""
        inspector = inspect(engine)
        columns = {col['name']: col for col in inspector.get_columns('prompt_versions')}

        required_columns = [
            'prompt_id', 'phase', 'template', 'parameters', 'version_number',
            'quality_score', 'created_at', 'created_by'
        ]

        for col_name in required_columns:
            assert col_name in columns, f"Column {col_name} not found in prompt_versions table"

    def test_policy_violations_table_structure(self):
        """Verify policy_violations table has correct columns"""
        inspector = inspect(engine)
        columns = {col['name']: col for col in inspector.get_columns('policy_violations')}

        required_columns = [
            'violation_id', 'feature_id', 'phase', 'policy_name', 'violation_type',
            'artifact_section', 'severity', 'created_at'
        ]

        for col_name in required_columns:
            assert col_name in columns, f"Column {col_name} not found in policy_violations table"

    def test_indexes_exist(self):
        """Verify critical indexes exist"""
        inspector = inspect(engine)

        # Check features table indexes
        features_indexes = [idx['name'] for idx in inspector.get_indexes('features')]
        assert any('owner_status' in idx for idx in features_indexes), "Missing owner_status index on features"
        assert any('phase_status' in idx for idx in features_indexes), "Missing phase_status index on features"

        # Check state_events table indexes
        state_indexes = [idx['name'] for idx in inspector.get_indexes('state_events')]
        assert any('feature_phase' in idx for idx in state_indexes), "Missing feature_phase index on state_events"
        assert any('feature_timestamp' in idx for idx in state_indexes), "Missing feature_timestamp index on state_events"

        # Check artifact_versions table indexes
        artifact_indexes = [idx['name'] for idx in inspector.get_indexes('artifact_versions')]
        assert any('feature_phase' in idx for idx in artifact_indexes), "Missing feature_phase index on artifact_versions"

    def test_foreign_keys_exist(self):
        """Verify foreign key constraints exist"""
        inspector = inspect(engine)

        # Check features table foreign keys
        features_fks = inspector.get_foreign_keys('features')
        assert any(fk['constrained_columns'] == ['owner_id'] for fk in features_fks), \
            "Missing owner_id foreign key on features"

        # Check state_events table foreign keys
        state_fks = inspector.get_foreign_keys('state_events')
        assert any(fk['constrained_columns'] == ['feature_id'] for fk in state_fks), \
            "Missing feature_id foreign key on state_events"
        assert any(fk['constrained_columns'] == ['user_id'] for fk in state_fks), \
            "Missing user_id foreign key on state_events"

    def test_connection_pooling_configured(self):
        """Verify connection pooling is configured"""
        from config import get_settings
        settings = get_settings()

        assert settings.database.pool_min >= 5, "Pool min should be at least 5"
        assert settings.database.pool_max >= 20, "Pool max should be at least 20"
        assert settings.database.pool_max >= settings.database.pool_min, \
            "Pool max should be >= pool min"


class TestMigrations:
    """Test database migrations"""

    def test_migrations_table_exists(self):
        """Verify schema_migrations table exists"""
        inspector = inspect(engine)
        tables = inspector.get_table_names()
        assert 'schema_migrations' in tables, "schema_migrations table not found"

    def test_migration_manager_initialization(self):
        """Verify migration manager can be initialized"""
        manager = MigrationManager()
        assert manager.migrations_dir is not None
        assert manager.engine is not None

    def test_get_migration_files(self):
        """Verify migration files can be discovered"""
        manager = MigrationManager()
        files = manager.get_migration_files()
        assert len(files) > 0, "No migration files found"
        assert any('001_initial_schema' in f for f in files), "Initial schema migration not found"

    def test_get_migration_status(self):
        """Verify migration status can be retrieved"""
        manager = MigrationManager()
        status = manager.get_migration_status()

        assert 'applied' in status
        assert 'pending' in status
        assert 'total_available' in status
        assert 'total_applied' in status
        assert status['total_available'] > 0


class TestDatabaseOperations:
    """Test basic database operations"""

    def test_database_connection(self):
        """Verify database connection works"""
        with engine.connect() as conn:
            result = conn.execute(text("SELECT 1"))
            assert result.scalar() == 1

    def test_session_creation(self):
        """Verify session can be created"""
        session = SessionLocal()
        try:
            assert session is not None
        finally:
            session.close()

    def test_user_model_creation(self):
        """Verify User model can be instantiated"""
        user = User(
            email="test@example.com",
            roles=["Developer"]
        )
        assert user.email == "test@example.com"
        assert user.roles == ["Developer"]

    def test_feature_model_creation(self):
        """Verify Feature model can be instantiated"""
        feature = Feature(
            name="Test Feature",
            description="Test Description",
            current_phase=1,
            status="initialized",
            owner_id="user-123"
        )
        assert feature.name == "Test Feature"
        assert feature.current_phase == 1

    def test_state_event_model_creation(self):
        """Verify StateEvent model can be instantiated"""
        event = StateEvent(
            feature_id="feature-123",
            phase=1,
            event_type="llm_generated",
            payload={"tokens": 1500}
        )
        assert event.event_type == "llm_generated"
        assert event.payload["tokens"] == 1500


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
