"""
Mock LLM Service for development and testing.

This module provides mock implementations of LLM functionality that return
predefined artifacts without making external API calls. Useful for:
- Development without LLM API keys
- Testing without external dependencies
- Rapid iteration and testing workflows

The mock service can be toggled via the USE_MOCK_LLM environment variable.
"""

import logging
from typing import Any, Dict

logger = logging.getLogger(__name__)


class MockLLMProvider:
    """
    Mock LLM provider that returns predefined artifacts for each phase.

    Simulates LLM behavior without making external API calls.
    """

    # Predefined artifacts for each phase
    MOCK_ARTIFACTS = {
        "requirements": """# Requirements Specification

## Overview
This is a mock requirements specification generated for development and testing purposes.

## User Stories

### Story 1: User Authentication
As a user, I want to authenticate with the system, so that I can access protected features.

#### Acceptance Criteria
1. WHEN a user enters valid credentials, THE system SHALL authenticate the user
2. WHEN a user enters invalid credentials, THE system SHALL reject the authentication
3. WHEN a user is authenticated, THE system SHALL issue a session token

### Story 2: Feature Creation
As a product owner, I want to create new features, so that the system can generate artifacts.

#### Acceptance Criteria
1. WHEN a user submits a feature description, THE system SHALL create a feature record
2. WHEN a feature is created, THE system SHALL trigger the artifact generation workflow
3. WHEN artifact generation completes, THE system SHALL notify the user

## Glossary

- **Feature**: A discrete software capability tracked through multiple phases
- **Artifact**: Generated output from the LLM (specification, design, code, etc.)
- **Phase**: A stage in the feature lifecycle (Requirements, Architecture, Implementation, etc.)
""",
        "architecture": """# Architecture Design Document

## System Overview
This is a mock architecture design generated for development and testing purposes.

## Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                    Frontend (React + TypeScript)                 │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│                    API Gateway (FastAPI)                         │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│                   Orchestrator Service                           │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│                    Data & External Services                      │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐           │
│  │ PostgreSQL   │  │ Redis        │  │ GitHub API   │           │
│  └──────────────┘  └──────────────┘  └──────────────┘           │
└─────────────────────────────────────────────────────────────────┘
```

## Components

### Frontend Service
- React-based UI for feature creation and review
- Communicates with backend via REST API
- Manages client-side state

### API Gateway
- FastAPI application
- Handles authentication and authorization
- Routes requests to orchestrator services

### Orchestrator Service
- Coordinates LLM calls
- Manages GitHub integration
- Maintains state machine

### Data Layer
- PostgreSQL for persistent storage
- Redis for caching and distributed locks
- GitHub for version control

## Design Decisions

1. **Microservices Architecture**: Separates concerns into distinct services
2. **Event-Driven State Machine**: Tracks feature lifecycle with events
3. **Async Processing**: Uses Redis queues for long-running operations
4. **Version Control Integration**: All artifacts stored in GitHub
""",
        "implementation": """# Implementation Skeleton

## Project Structure

```
apps/backend/
├── models.py              # Database models
├── routes/
│   ├── features.py        # Feature CRUD endpoints
│   ├── reviews.py         # Review and approval endpoints
│   └── comments.py        # Comment thread endpoints
├── services/
│   ├── feature_service.py # Feature business logic
│   ├── llm_service.py     # LLM integration
│   └── github_service.py  # GitHub integration
├── database.py            # Database connection
└── main.py                # FastAPI application

apps/frontend/
├── src/
│   ├── components/
│   │   ├── Dashboard.tsx      # Feature list view
│   │   ├── PhaseDetail.tsx    # Artifact review view
│   │   └── Settings.tsx       # Configuration view
│   ├── pages/
│   │   ├── index.tsx          # Home page
│   │   └── auth.tsx           # Authentication page
│   └── App.tsx                # Main application
```

## Core Classes

### Feature Model
```python
class Feature(Base):
    __tablename__ = "features"

    feature_id: str = Column(String, primary_key=True)
    name: str = Column(String, nullable=False)
    description: str = Column(String, nullable=False)
    current_phase: int = Column(Integer, default=1)
    status: str = Column(String, default="initialized")
    owner_id: str = Column(String, ForeignKey("users.user_id"))
    created_at: datetime = Column(DateTime, default=datetime.utcnow)
```

### FeatureService
```python
class FeatureService:
    def create_feature(self, name: str, description: str, owner_id: str) -> Feature:
        # Create feature and trigger Phase 1
        pass

    def get_feature(self, feature_id: str) -> Feature:
        # Retrieve feature details
        pass

    def list_features(self, skip: int = 0, limit: int = 10) -> List[Feature]:
        # List features with pagination
        pass
```

## API Endpoints

### Feature Management
- `POST /api/features` - Create feature
- `GET /api/features` - List features
- `GET /api/features/{feature_id}` - Get feature details
- `DELETE /api/features/{feature_id}` - Delete feature

### Review & Approval
- `GET /api/features/{feature_id}/phases/{phase}` - Get phase artifact
- `POST /api/features/{feature_id}/phases/{phase}/approve` - Approve phase
- `POST /api/features/{feature_id}/phases/{phase}/request-change` - Request changes

## Implementation Notes

1. All endpoints require JWT authentication
2. RBAC checks enforce role-based permissions
3. State machine ensures proper phase ordering
4. Idempotency keys prevent duplicate processing
5. Error handling returns standardized error responses
""",
        "tests": """# Test Suite

## Unit Tests

### Test Feature Service
```python
def test_create_feature():
    service = FeatureService(db)
    feature = service.create_feature(
        name="User Auth",
        description="Implement user authentication",
        owner_id="user-123"
    )
    assert feature.name == "User Auth"
    assert feature.current_phase == 1
    assert feature.status == "initialized"

def test_get_feature():
    service = FeatureService(db)
    feature = service.get_feature("feature-123")
    assert feature is not None
    assert feature.feature_id == "feature-123"

def test_list_features():
    service = FeatureService(db)
    features = service.list_features(skip=0, limit=10)
    assert len(features) <= 10
```

### Test LLM Service
```python
@pytest.mark.asyncio
async def test_generate_artifact():
    service = LLMChainService(prompt_service)
    artifact = await service.generate_artifact(
        phase=1,
        feature_name="User Auth",
        feature_description="Implement user authentication"
    )
    assert artifact is not None
    assert len(artifact) > 0
```

## Integration Tests

### Test Feature Creation Workflow
```python
@pytest.mark.asyncio
async def test_feature_creation_workflow():
    # Create feature
    feature = await feature_service.create_feature(...)

    # Verify Phase 1 triggered
    assert feature.current_phase == 1

    # Verify artifact generated
    artifact = await llm_service.generate_artifact(...)
    assert artifact is not None

    # Verify PR created
    pr = await github_service.create_pr(...)
    assert pr is not None
```

## Test Coverage

- Feature CRUD operations: 100%
- LLM artifact generation: 100%
- State machine transitions: 100%
- Error handling: 100%
- API endpoints: 100%
""",
        "ci_cd": """# CI/CD Pipeline Configuration

## GitHub Actions Workflow

```yaml
name: CI/CD Pipeline

on:
  push:
    branches: [main, develop]
  pull_request:
    branches: [main, develop]

jobs:
  lint:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      - uses: actions/setup-python@v4
        with:
          python-version: '3.10'
      - run: pip install black flake8 isort mypy
      - run: black --check apps/backend/
      - run: flake8 apps/backend/
      - run: isort --check-only apps/backend/
      - run: mypy apps/backend/

  test:
    runs-on: ubuntu-latest
    services:
      postgres:
        image: postgres:15
        env:
          POSTGRES_PASSWORD: postgres
      redis:
        image: redis:7
    steps:
      - uses: actions/checkout@v3
      - uses: actions/setup-python@v4
        with:
          python-version: '3.10'
      - run: pip install -r apps/backend/requirements.txt
      - run: pytest apps/backend/ --cov=apps/backend/ --cov-report=xml
      - uses: codecov/codecov-action@v3

  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      - uses: docker/setup-buildx-action@v2
      - uses: docker/build-push-action@v4
        with:
          context: apps/backend
          push: false
```

## Deployment Configuration

### Docker Compose (Development)
```yaml
version: '3.8'
services:
  postgres:
    image: postgres:15
    environment:
      POSTGRES_PASSWORD: postgres
  redis:
    image: redis:7
  backend:
    build: apps/backend
    ports:
      - "8000:8000"
  frontend:
    build: apps/frontend
    ports:
      - "3000:3000"
```

### Kubernetes Manifests (Production)
```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: backend
spec:
  replicas: 3
  selector:
    matchLabels:
      app: backend
  template:
    metadata:
      labels:
        app: backend
    spec:
      containers:
      - name: backend
        image: backend:latest
        ports:
        - containerPort: 8000
```
""",
        "deployment": """# Deployment Guide

## Prerequisites

- Docker and Docker Compose installed
- PostgreSQL 15+
- Redis 7+
- Python 3.10+
- Node.js 18+

## Local Development Setup

1. Clone the repository
2. Create `.env` file with configuration
3. Run `docker-compose up` to start services
4. Run migrations: `python -m alembic upgrade head`
5. Start backend: `uvicorn main:app --reload`
6. Start frontend: `npm run dev`

## Production Deployment

1. Build Docker images
2. Push to container registry
3. Deploy to Kubernetes cluster
4. Configure ingress and TLS
5. Set up monitoring and logging

## Environment Variables

```
DATABASE_URL=postgresql://user:password@host:5432/db
REDIS_URL=redis://host:6379/0
GITHUB_TOKEN=ghp_...
OPENAI_API_KEY=sk-...
JWT_SECRET_KEY=your-secret-key
```

## Health Checks

- `/health` - Basic health check
- `/health/db` - Database connectivity
- `/health/redis` - Redis connectivity
- `/health/liveness` - Kubernetes liveness probe
""",
        "monitoring": """# Monitoring & Observability

## Prometheus Metrics

```yaml
# LLM Metrics
llm_calls_total{provider="openai",model="gpt-4"}
llm_call_duration_seconds{provider="openai",model="gpt-4"}
llm_tokens_used{provider="openai",model="gpt-4",type="input"}
llm_tokens_used{provider="openai",model="gpt-4",type="output"}
llm_cost_usd{provider="openai",model="gpt-4"}

# API Metrics
http_requests_total{method="POST",endpoint="/api/features",status="200"}
http_request_duration_seconds{method="POST",endpoint="/api/features"}

# Database Metrics
db_query_duration_seconds{query="select_features"}
db_connection_pool_size{pool="main"}
```

## Grafana Dashboards

### LLM Performance Dashboard
- LLM call latency (p50, p95, p99)
- Token usage by provider and model
- Cost tracking by phase
- Error rates and retry attempts

### Application Dashboard
- Request latency by endpoint
- Error rates by endpoint
- Database query performance
- Redis cache hit rates

## Alerting Rules

```yaml
- alert: HighLLMLatency
  expr: llm_call_duration_seconds > 60
  for: 5m
  annotations:
    summary: "LLM call latency is high"

- alert: HighErrorRate
  expr: rate(http_requests_total{status=~"5.."}[5m]) > 0.05
  for: 5m
  annotations:
    summary: "High error rate detected"

- alert: DatabaseConnectionPoolExhausted
  expr: db_connection_pool_size >= 20
  for: 5m
  annotations:
    summary: "Database connection pool exhausted"
```

## Logging

All events are logged in JSON format with structured fields:
- timestamp
- level (DEBUG, INFO, WARNING, ERROR)
- service
- request_id
- user_id
- feature_id
- message
- context (additional fields)

Logs are stored in PostgreSQL and can be queried via the History API.
""",
    }

    def __init__(self) -> None:
        """Initialize mock LLM provider."""
        self.call_count = 0
        self.total_tokens = 0

    def initialize(self) -> bool:
        """
        Initialize mock LLM provider.

        Returns:
            True (always succeeds for mock)
        """
        logger.info("Initialized mock LLM provider")
        return True

    def get_llm(self) -> "MockLLMProvider":
        """
        Get the mock LLM instance.

        Returns:
            Self (MockLLMProvider instance)
        """
        return self

    def get_llm_with_callbacks(self, phase: str) -> "MockLLMProvider":
        """
        Get mock LLM with callbacks (no-op for mock).

        Args:
            phase: Phase name

        Returns:
            Self (MockLLMProvider instance)
        """
        return self

    def invoke(self, input_data: Dict[str, str]) -> "MockLLMResult":
        """
        Invoke mock LLM with input data.

        Args:
            input_data: Dictionary with feature_name, feature_description, etc.

        Returns:
            MockLLMResult with predefined artifact
        """
        self.call_count += 1

        # Extract phase from input or use default
        phase_name = input_data.get("phase", "requirements")

        # Get predefined artifact for phase
        artifact = self.MOCK_ARTIFACTS.get(phase_name, self.MOCK_ARTIFACTS["requirements"])

        # Simulate token usage (rough estimate)
        estimated_tokens = len(artifact.split()) * 1.3  # Rough token estimate
        self.total_tokens += int(estimated_tokens)

        logger.info(
            "Mock LLM invoked",
            extra={
                "phase": phase_name,
                "call_count": self.call_count,
                "estimated_tokens": int(estimated_tokens),
            },
        )

        return MockLLMResult(content=artifact)

    def get_token_stats(self) -> Dict[str, Any]:
        """
        Get mock token statistics.

        Returns:
            Dictionary with mock token stats
        """
        return {
            "provider": "mock",
            "model": "mock-model",
            "total_input_tokens": self.total_tokens,
            "total_output_tokens": 0,
            "total_tokens": self.total_tokens,
            "total_cost": 0.0,
            "call_count": self.call_count,
            "avg_cost_per_call": 0.0,
        }

    def reset_token_stats(self) -> None:
        """Reset mock token statistics."""
        self.call_count = 0
        self.total_tokens = 0
        logger.info("Reset mock token statistics")


class MockLLMResult:
    """Mock LLM result object."""

    def __init__(self, content: str) -> None:
        """
        Initialize mock LLM result.

        Args:
            content: The artifact content
        """
        self.content = content

    def __str__(self) -> str:
        """Return content as string."""
        return self.content


class MockLLMChain:
    """Mock LLMChain that simulates LangChain LLMChain behavior."""

    def __init__(self, mock_provider: MockLLMProvider, phase: int) -> None:
        """
        Initialize mock LLMChain.

        Args:
            mock_provider: MockLLMProvider instance
            phase: Phase number (1-7)
        """
        self.mock_provider = mock_provider
        self.phase = phase
        self.phase_names = {
            1: "requirements",
            2: "architecture",
            3: "implementation",
            4: "tests",
            5: "ci_cd",
            6: "deployment",
            7: "monitoring",
        }

    def invoke(self, input_data: Dict[str, str]) -> MockLLMResult:
        """
        Invoke mock LLMChain.

        Args:
            input_data: Dictionary with input variables

        Returns:
            MockLLMResult with artifact
        """
        # Add phase to input data for mock provider
        input_data_with_phase = {
            **input_data,
            "phase": self.phase_names.get(self.phase, "requirements"),
        }
        return self.mock_provider.invoke(input_data_with_phase)

    def __or__(self, other: Any) -> "MockLLMChain":
        """Support pipe operator (|) for LangChain compatibility."""
        return self
