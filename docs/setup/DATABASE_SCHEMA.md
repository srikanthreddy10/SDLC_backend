# Database Schema Documentation

## Overview

The AI Feature Generator system uses PostgreSQL as its primary data store. The schema is designed to support:
- Feature lifecycle management across 7 phases
- Complete audit trail via state machine events
- Artifact versioning and rollback
- Idempotent webhook processing
- Prompt versioning and quality tracking
- Policy compliance violation tracking

## Connection Pooling

- **Min Pool Size**: 5 connections
- **Max Pool Size**: 20 connections
- **Pool Pre-ping**: Enabled (tests connections before use)
- **Configuration**: Managed via `DATABASE_POOL_MIN` and `DATABASE_POOL_MAX` environment variables

## Tables

### 1. Users Table
Stores user information and authentication data.

```sql
CREATE TABLE users (
    user_id VARCHAR(36) PRIMARY KEY,
    github_username VARCHAR(255) UNIQUE,
    email VARCHAR(255) UNIQUE NOT NULL,
    password_hash VARCHAR(255),
    roles JSON NOT NULL DEFAULT '[]',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    is_active BOOLEAN NOT NULL DEFAULT TRUE
);
```

**Indexes**:
- `idx_user_email` - Fast email lookups
- `idx_user_email_active` - Email + active status
- `idx_user_github_username` - GitHub username lookups
- `idx_user_is_active` - Filter active users
- `idx_user_created_at` - Timeline queries

**Key Fields**:
- `user_id`: UUID primary key
- `github_username`: Optional GitHub username (unique)
- `email`: Email address (unique, required)
- `password_hash`: Hashed password for local auth
- `roles`: JSON array of user roles (PM, Architect, Developer, QA, DevOps, Security, SRE, Admin)
- `is_active`: Soft-delete flag

### 2. Features Table
Represents a software feature being generated through the system.

```sql
CREATE TABLE features (
    feature_id VARCHAR(36) PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    description TEXT NOT NULL,
    current_phase INTEGER NOT NULL DEFAULT 1,
    status VARCHAR(50) NOT NULL,
    owner_id VARCHAR(36) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    due_date TIMESTAMP,
    is_deleted BOOLEAN NOT NULL DEFAULT FALSE,
    deleted_at TIMESTAMP,
    FOREIGN KEY (owner_id) REFERENCES users(user_id),
    CHECK (current_phase >= 1 AND current_phase <= 7)
);
```

**Indexes**:
- `idx_feature_name` - Feature name searches
- `idx_feature_status` - Filter by status
- `idx_feature_owner_id` - User's features
- `idx_feature_owner_status` - User's features by status
- `idx_feature_phase_status` - Phase and status queries
- `idx_feature_created_at` - Timeline queries
- `idx_feature_is_deleted` - Soft-delete queries

**Key Fields**:
- `feature_id`: UUID primary key
- `name`: Feature name
- `description`: Feature description
- `current_phase`: Current phase (1-7)
- `status`: Feature status (initialized, phase-X-in-progress, phase-X-approved, completed, failed, merge-failed)
- `owner_id`: Feature owner (foreign key to users)
- `is_deleted`: Soft-delete flag
- `deleted_at`: Soft-delete timestamp

### 3. State Events Table
Audit trail of all feature lifecycle events (state machine).

```sql
CREATE TABLE state_events (
    event_id VARCHAR(36) PRIMARY KEY,
    feature_id VARCHAR(36) NOT NULL,
    phase INTEGER NOT NULL,
    event_type VARCHAR(50) NOT NULL,
    timestamp TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    user_id VARCHAR(36),
    payload JSON NOT NULL DEFAULT '{}',
    FOREIGN KEY (feature_id) REFERENCES features(feature_id),
    FOREIGN KEY (user_id) REFERENCES users(user_id),
    CHECK (phase >= 1 AND phase <= 7)
);
```

**Indexes**:
- `idx_state_event_feature_id` - Events for a feature
- `idx_state_event_phase` - Events by phase
- `idx_state_event_type` - Events by type
- `idx_state_event_timestamp` - Timeline queries
- `idx_state_event_user_id` - Events by user
- `idx_state_event_feature_phase` - Feature + phase queries
- `idx_state_event_feature_timestamp` - Feature timeline
- `idx_state_event_type_timestamp` - Event type timeline

**Key Fields**:
- `event_id`: UUID primary key
- `feature_id`: Reference to feature
- `phase`: Phase number (1-7)
- `event_type`: Event type (llm_generated, pr_created, approved, rejected, regenerated, merged, failed, drift_alert, policy_violation)
- `timestamp`: Event timestamp
- `user_id`: User who triggered event (optional)
- `payload`: JSON object with event-specific data

**Event Payload Examples**:
```json
{
  "llm_generated": {
    "artifact_type": "markdown",
    "tokens_used": 1500,
    "cost": 0.045
  },
  "pr_created": {
    "pr_url": "https://github.com/...",
    "pr_number": 123
  },
  "approved": {
    "reviewer_id": "user-123",
    "next_phase": 2
  }
}
```

### 4. Artifact Versions Table
Stores all versions of generated artifacts for each phase.

```sql
CREATE TABLE artifact_versions (
    version_id VARCHAR(36) PRIMARY KEY,
    feature_id VARCHAR(36) NOT NULL,
    phase INTEGER NOT NULL,
    artifact_content TEXT NOT NULL,
    artifact_type VARCHAR(50) NOT NULL,
    version_number INTEGER NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    regeneration_reason TEXT,
    FOREIGN KEY (feature_id) REFERENCES features(feature_id),
    UNIQUE (feature_id, phase, version_number),
    CHECK (phase >= 1 AND phase <= 7),
    CHECK (version_number >= 1)
);
```

**Indexes**:
- `idx_artifact_feature_id` - Artifacts for a feature
- `idx_artifact_phase` - Artifacts by phase
- `idx_artifact_feature_phase` - Feature + phase artifacts
- `idx_artifact_feature_version` - Feature + version queries
- `idx_artifact_created_at` - Timeline queries

**Key Fields**:
- `version_id`: UUID primary key
- `feature_id`: Reference to feature
- `phase`: Phase number (1-7)
- `artifact_content`: The actual artifact content (Markdown, PlantUML, code, YAML)
- `artifact_type`: Type of artifact (markdown, plantuml, code, yaml)
- `version_number`: Version number for this phase (1, 2, 3, ...)
- `regeneration_reason`: Reason for regeneration (optional)

### 5. Idempotency Keys Table
Prevents duplicate webhook processing.

```sql
CREATE TABLE idempotency_keys (
    key VARCHAR(64) PRIMARY KEY,
    status VARCHAR(20) NOT NULL,
    result JSON,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    ttl_expires_at TIMESTAMP NOT NULL
);
```

**Indexes**:
- `idx_idempotency_status` - Filter by status
- `idx_idempotency_expires_at` - Cleanup queries
- `idx_idempotency_status_expires` - Status + expiration

**Key Fields**:
- `key`: SHA-256 hash of webhook source, event type, feature ID, and payload
- `status`: Processing status (processing, completed)
- `result`: Result data from processing (optional)
- `ttl_expires_at`: Expiration timestamp (7 days from creation)

**Key Generation**:
```python
import hashlib
key = hashlib.sha256(
    f"{webhook_source}:{event_type}:{feature_id}:{payload_hash}".encode()
).hexdigest()
```

### 6. Prompt Versions Table
Stores LLM prompt templates with versioning and quality scores.

```sql
CREATE TABLE prompt_versions (
    prompt_id VARCHAR(36) PRIMARY KEY,
    phase INTEGER NOT NULL,
    template TEXT NOT NULL,
    parameters JSON NOT NULL DEFAULT '{}',
    version_number INTEGER NOT NULL,
    quality_score FLOAT,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    created_by VARCHAR(36) NOT NULL,
    FOREIGN KEY (created_by) REFERENCES users(user_id),
    UNIQUE (phase, version_number),
    CHECK (phase >= 1 AND phase <= 7),
    CHECK (version_number >= 1),
    CHECK (quality_score IS NULL OR (quality_score >= 0.0 AND quality_score <= 1.0))
);
```

**Indexes**:
- `idx_prompt_phase` - Prompts by phase
- `idx_prompt_phase_version` - Phase + version queries
- `idx_prompt_created_by` - Prompts by creator
- `idx_prompt_created_at` - Timeline queries

**Key Fields**:
- `prompt_id`: UUID primary key
- `phase`: Phase number (1-7)
- `template`: Prompt template text
- `parameters`: JSON object with LLM parameters (temperature, max_tokens, top_p)
- `version_number`: Version number for this phase
- `quality_score`: Quality score from PromptFoo (0.0-1.0, optional)
- `created_by`: User who created this version

**Parameters Example**:
```json
{
  "temperature": 0.3,
  "max_tokens": 2000,
  "top_p": 0.9,
  "context_window": 4000
}
```

### 7. Policy Violations Table
Tracks policy compliance violations detected in artifacts.

```sql
CREATE TABLE policy_violations (
    violation_id VARCHAR(36) PRIMARY KEY,
    feature_id VARCHAR(36) NOT NULL,
    phase INTEGER NOT NULL,
    policy_name VARCHAR(255) NOT NULL,
    violation_type VARCHAR(100) NOT NULL,
    artifact_section TEXT NOT NULL,
    severity VARCHAR(20) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (feature_id) REFERENCES features(feature_id),
    CHECK (phase >= 1 AND phase <= 7)
);
```

**Indexes**:
- `idx_policy_violation_feature_id` - Violations for a feature
- `idx_policy_violation_phase` - Violations by phase
- `idx_policy_violation_policy_name` - Violations by policy
- `idx_policy_violation_severity` - Filter by severity
- `idx_policy_violation_created_at` - Timeline queries

**Key Fields**:
- `violation_id`: UUID primary key
- `feature_id`: Reference to feature
- `phase`: Phase number (1-7)
- `policy_name`: Name of the violated policy
- `violation_type`: Type of violation
- `artifact_section`: Section of artifact where violation occurred
- `severity`: Severity level (warning, error)

## Migrations

Migrations are stored in `apps/backend/migrations/` directory and are applied automatically on application startup.

### Running Migrations

**Automatic (on startup)**:
Migrations run automatically when the FastAPI application starts.

**Manual**:
```bash
python apps/backend/init_db.py
```

**Check Status**:
```bash
python -c "from migration_manager import get_migration_status; import json; print(json.dumps(get_migration_status(), indent=2))"
```

## Performance Considerations

### Query Optimization
- All frequently queried columns have indexes
- Composite indexes for common query patterns
- Foreign key indexes for joins
- Partial indexes for soft-deletes

### Connection Pooling
- Min 5 connections for baseline load
- Max 20 connections for peak load
- Pre-ping enabled to detect stale connections
- Automatic connection recycling

### Data Retention
- Soft-delete for features (90-day retention)
- Idempotency keys expire after 7 days
- Logs retained for 180 days
- Artifact versions retained indefinitely

## Backup & Recovery

### Backup Strategy
```bash
# Full backup
pg_dump -h localhost -U postgres ai_feature_generator > backup.sql

# Compressed backup
pg_dump -h localhost -U postgres ai_feature_generator | gzip > backup.sql.gz
```

### Recovery
```bash
# From SQL file
psql -h localhost -U postgres ai_feature_generator < backup.sql

# From compressed file
gunzip -c backup.sql.gz | psql -h localhost -U postgres ai_feature_generator
```

## Monitoring Queries

### Feature Status Overview
```sql
SELECT status, COUNT(*) as count
FROM features
WHERE is_deleted = FALSE
GROUP BY status
ORDER BY count DESC;
```

### Recent Events
```sql
SELECT e.event_type, COUNT(*) as count, MAX(e.timestamp) as latest
FROM state_events e
WHERE e.timestamp > NOW() - INTERVAL '24 hours'
GROUP BY e.event_type
ORDER BY latest DESC;
```

### Policy Violations
```sql
SELECT policy_name, severity, COUNT(*) as count
FROM policy_violations
WHERE created_at > NOW() - INTERVAL '7 days'
GROUP BY policy_name, severity
ORDER BY count DESC;
```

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

## Troubleshooting

### Connection Pool Exhaustion
If you see "QueuePool limit exceeded" errors:
1. Check active connections: `SELECT count(*) FROM pg_stat_activity;`
2. Increase `DATABASE_POOL_MAX` environment variable
3. Check for connection leaks in application code

### Slow Queries
1. Enable query logging: Set `DEBUG=true` in environment
2. Check query plans: `EXPLAIN ANALYZE <query>`
3. Verify indexes exist: `\d <table_name>` in psql

### Migration Failures
1. Check migration status: `python init_db.py`
2. Review logs for specific errors
3. Manually inspect `schema_migrations` table
4. Rollback if needed: `python -c "from migration_manager import MigrationManager; MigrationManager().rollback_migration('001_initial_schema.sql')"`
