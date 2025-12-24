# Database Setup Guide

## Quick Start

### 1. Prerequisites
- PostgreSQL 12+ installed and running
- Python 3.9+ with pip
- Environment variables configured (see `.env.example`)

### 2. Install Dependencies
```bash
cd apps/backend
pip install -r requirements.txt
```

### 3. Configure Environment
Copy `.env.example` to `.env` and update with your database credentials:
```bash
cp .env.example .env
```

Key database variables:
```env
DATABASE_URL=postgresql://postgres:postgres@localhost:5432/ai_feature_generator
DATABASE_POOL_MIN=5
DATABASE_POOL_MAX=20
```

### 4. Initialize Database
```bash
python init_db.py
```

This will:
1. Create the `schema_migrations` table
2. Run all pending migrations
3. Create all required tables with indexes

### 5. Verify Setup
```bash
# Check migration status
python -c "from migration_manager import get_migration_status; import json; print(json.dumps(get_migration_status(), indent=2))"

# Test database connection
python -c "from database import engine; engine.connect(); print('✓ Database connection successful')"
```

## Database Architecture

### Tables Overview

| Table | Purpose | Records |
|-------|---------|---------|
| `users` | User accounts and authentication | ~100-1000 |
| `features` | Software features being generated | ~100-10000 |
| `state_events` | Audit trail of all events | ~1000-100000 |
| `artifact_versions` | Generated artifact versions | ~500-50000 |
| `idempotency_keys` | Webhook deduplication | ~100-1000 (7-day TTL) |
| `prompt_versions` | LLM prompt templates | ~50-500 |
| `policy_violations` | Policy compliance violations | ~100-10000 |
| `schema_migrations` | Migration tracking | ~10-100 |

### Connection Pooling

The system uses SQLAlchemy's QueuePool with:
- **Min connections**: 5 (baseline load)
- **Max connections**: 20 (peak load)
- **Pre-ping**: Enabled (detects stale connections)
- **Overflow**: 15 additional connections allowed

This configuration supports:
- Concurrent API requests
- Background async tasks
- Webhook processing
- Scheduled jobs

### Indexes

All frequently queried columns have indexes:

**Features Table**:
- `owner_id, status` - User's features by status
- `current_phase, status` - Features by phase and status
- `created_at` - Timeline queries
- `is_deleted` - Soft-delete queries

**State Events Table**:
- `feature_id, phase` - Events for a feature phase
- `feature_id, timestamp` - Feature timeline
- `event_type, timestamp` - Event type timeline

**Artifact Versions Table**:
- `feature_id, phase` - Artifacts for a feature phase
- `feature_id, version_number` - Version lookups

**Other Tables**:
- Indexes on all foreign keys
- Indexes on frequently filtered columns
- Composite indexes for common query patterns

## Migrations

### Migration System

Migrations are stored in `apps/backend/migrations/` and use SQL format for maximum compatibility.

**Migration Files**:
- `001_initial_schema.sql` - Creates all core tables
- Future migrations follow the same naming pattern

**Migration Tracking**:
- Tracked in `schema_migrations` table
- Includes migration name and applied timestamp
- Prevents duplicate execution

### Running Migrations

**Automatic (Recommended)**:
Migrations run automatically when the FastAPI application starts.

**Manual**:
```bash
python init_db.py
```

**Check Status**:
```bash
python -c "from migration_manager import get_migration_status; import json; print(json.dumps(get_migration_status(), indent=2))"
```

**Rollback** (if needed):
```python
from migration_manager import MigrationManager
manager = MigrationManager()
manager.rollback_migration('001_initial_schema.sql')
```

## Data Models

### User Model
```python
from models import User

user = User(
    email="user@example.com",
    github_username="github_user",
    roles=["Developer", "Architect"],
    is_active=True
)
```

### Feature Model
```python
from models import Feature

feature = Feature(
    name="User Authentication",
    description="Implement OAuth2 authentication",
    current_phase=1,
    status="initialized",
    owner_id="user-123"
)
```

### State Event Model
```python
from models import StateEvent

event = StateEvent(
    feature_id="feature-123",
    phase=1,
    event_type="llm_generated",
    payload={
        "artifact_type": "markdown",
        "tokens_used": 1500,
        "cost": 0.045
    }
)
```

### Artifact Version Model
```python
from models import ArtifactVersion

artifact = ArtifactVersion(
    feature_id="feature-123",
    phase=1,
    artifact_content="# Requirements\n...",
    artifact_type="markdown",
    version_number=1
)
```

## Common Operations

### Create a User
```python
from database import SessionLocal
from models import User

session = SessionLocal()
user = User(
    email="newuser@example.com",
    roles=["Developer"]
)
session.add(user)
session.commit()
session.close()
```

### Create a Feature
```python
from database import SessionLocal
from models import Feature

session = SessionLocal()
feature = Feature(
    name="New Feature",
    description="Feature description",
    current_phase=1,
    status="initialized",
    owner_id="user-123"
)
session.add(feature)
session.commit()
session.close()
```

### Record a State Event
```python
from database import SessionLocal
from models import StateEvent

session = SessionLocal()
event = StateEvent(
    feature_id="feature-123",
    phase=1,
    event_type="llm_generated",
    payload={"tokens": 1500}
)
session.add(event)
session.commit()
session.close()
```

### Query Features by Owner
```python
from database import SessionLocal
from models import Feature

session = SessionLocal()
features = session.query(Feature).filter(
    Feature.owner_id == "user-123",
    Feature.is_deleted == False
).all()
session.close()
```

### Get Feature Timeline
```python
from database import SessionLocal
from models import StateEvent

session = SessionLocal()
events = session.query(StateEvent).filter(
    StateEvent.feature_id == "feature-123"
).order_by(StateEvent.timestamp.desc()).all()
session.close()
```

## Performance Tuning

### Connection Pool Tuning
Adjust based on your workload:

```env
# For light load (< 10 concurrent requests)
DATABASE_POOL_MIN=3
DATABASE_POOL_MAX=10

# For medium load (10-50 concurrent requests)
DATABASE_POOL_MIN=5
DATABASE_POOL_MAX=20

# For heavy load (> 50 concurrent requests)
DATABASE_POOL_MIN=10
DATABASE_POOL_MAX=50
```

### Query Optimization
Enable query logging in development:
```env
DEBUG=true
```

This logs all SQL queries to help identify slow queries.

### Index Monitoring
Check index usage:
```sql
SELECT schemaname, tablename, indexname, idx_scan
FROM pg_stat_user_indexes
ORDER BY idx_scan DESC;
```

## Backup & Recovery

### Backup Database
```bash
# Full backup
pg_dump -h localhost -U postgres ai_feature_generator > backup.sql

# Compressed backup
pg_dump -h localhost -U postgres ai_feature_generator | gzip > backup.sql.gz

# With custom format (faster restore)
pg_dump -h localhost -U postgres -Fc ai_feature_generator > backup.dump
```

### Restore Database
```bash
# From SQL file
psql -h localhost -U postgres ai_feature_generator < backup.sql

# From compressed file
gunzip -c backup.sql.gz | psql -h localhost -U postgres ai_feature_generator

# From custom format
pg_restore -h localhost -U postgres -d ai_feature_generator backup.dump
```

### Automated Backups
Create a cron job:
```bash
# Daily backup at 2 AM
0 2 * * * pg_dump -h localhost -U postgres ai_feature_generator | gzip > /backups/ai_feature_generator_$(date +\%Y\%m\%d).sql.gz
```

## Monitoring

### Database Size
```sql
SELECT
    schemaname,
    tablename,
    pg_size_pretty(pg_total_relation_size(schemaname||'.'||tablename)) as size
FROM pg_tables
WHERE schemaname NOT IN ('pg_catalog', 'information_schema')
ORDER BY pg_total_relation_size(schemaname||'.'||tablename) DESC;
```

### Active Connections
```sql
SELECT count(*) FROM pg_stat_activity;
```

### Slow Queries
```sql
SELECT query, calls, mean_time, max_time
FROM pg_stat_statements
ORDER BY mean_time DESC
LIMIT 10;
```

### Table Statistics
```sql
SELECT
    schemaname,
    tablename,
    n_live_tup as live_rows,
    n_dead_tup as dead_rows,
    last_vacuum,
    last_autovacuum
FROM pg_stat_user_tables
ORDER BY n_live_tup DESC;
```

## Troubleshooting

### Connection Pool Exhausted
**Error**: `QueuePool limit exceeded`

**Solution**:
1. Increase `DATABASE_POOL_MAX`
2. Check for connection leaks: `SELECT count(*) FROM pg_stat_activity;`
3. Restart application to reset connections

### Migration Failures
**Error**: `Failed to apply migration`

**Solution**:
1. Check migration status: `python init_db.py`
2. Review logs for specific errors
3. Manually inspect `schema_migrations` table
4. Check database permissions

### Slow Queries
**Error**: Queries taking > 1 second

**Solution**:
1. Enable query logging: `DEBUG=true`
2. Check query plans: `EXPLAIN ANALYZE <query>`
3. Verify indexes exist: `\d <table_name>` in psql
4. Consider adding new indexes

### Foreign Key Violations
**Error**: `violates foreign key constraint`

**Solution**:
1. Ensure referenced records exist
2. Check cascade delete settings
3. Verify data integrity

## Docker Setup

### Using Docker Compose
```bash
# Start PostgreSQL
docker-compose up -d postgres

# Wait for PostgreSQL to be ready
sleep 10

# Initialize database
docker-compose exec backend python init_db.py

# Verify setup
docker-compose exec backend python -c "from database import engine; engine.connect(); print('✓ Database connection successful')"
```

### Environment Variables
```env
POSTGRES_USER=postgres
POSTGRES_PASSWORD=postgres
POSTGRES_DB=ai_feature_generator
DATABASE_URL=postgresql://postgres:postgres@postgres:5432/ai_feature_generator
```

## Production Checklist

- [ ] Database backups configured
- [ ] Connection pool tuned for expected load
- [ ] Monitoring and alerting set up
- [ ] Query logging enabled for slow query detection
- [ ] Indexes verified and optimized
- [ ] Foreign key constraints verified
- [ ] Data retention policies configured
- [ ] Encryption at rest enabled (if required)
- [ ] SSL/TLS for database connections enabled
- [ ] Regular maintenance jobs scheduled (VACUUM, ANALYZE)

## Support

For issues or questions:
1. Check logs: `docker-compose logs backend`
2. Verify database connection: `python -c "from database import engine; engine.connect()"`
3. Check migration status: `python init_db.py`
4. Review DATABASE_SCHEMA.md for detailed schema documentation
