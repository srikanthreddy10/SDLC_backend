# SDLC Backend - AI User Story Generation API

FastAPI-based backend for AI-powered user story generation with quality assessment.

## Features

- 🤖 **AI User Story Generation** - Multiple prompt templates (v1.0-v2.0)
- 📊 **Quality Assessment** - EARS compliance, semantic coherence, specificity scoring
- 🔐 **Authentication** - FastAPI-Users with JWT tokens and GitHub OAuth
- 📝 **User Management** - Complete user lifecycle with roles and permissions
- 🎯 **Feedback System** - User feedback collection and story refinement
- 📈 **Analytics** - MLflow tracking and performance metrics
- 🔄 **Circuit Breakers** - Resilient LLM integration with timeout detection
- 🗄️ **Database** - PostgreSQL with Alembic migrations
- ⚡ **Caching** - Redis for performance optimization

## Quick Start

### Prerequisites
- Python 3.10+
- PostgreSQL
- Redis
- Docker (optional)

### Installation

```bash
# Install dependencies
pip install -r requirements.txt

# Set up environment
cp .env.example .env
# Edit .env with your configuration

# Run database migrations
alembic upgrade head

# Start the server
uvicorn main:app --host 0.0.0.0 --port 8001 --reload
```

### Docker Setup

```bash
# Start infrastructure services
docker-compose up -d postgres redis chromadb redis-commander

# The API will be available at http://localhost:8001
# API Documentation: http://localhost:8001/docs
```

## API Endpoints

### Authentication
- `POST /api/auth/register` - User registration
- `POST /api/auth/jwt/login` - User login
- `GET /api/users/me` - Current user info

### User Stories
- `POST /api/user-stories/generate` - Generate user story from requirement
- `GET /api/user-stories` - List user stories with filters
- `GET /api/user-stories/recent` - Recent user stories
- `GET /api/user-stories/stats` - User statistics
- `GET /api/user-stories/{id}` - Get story details

### Health & Monitoring
- `GET /health` - Basic health check
- `GET /health/db` - Database connectivity
- `GET /health/redis` - Redis connectivity

## Configuration

Key environment variables:

```bash
# Database
DATABASE_HOST=localhost
DATABASE_PORT=5433
DB_NAME=ai_feature_generator

# LLM Provider
LLM_PROVIDER=ollama
OLLAMA_MODEL=qwen3-coder:480b-cloud
PROMPT_VERSION=v1.1

# Authentication
JWT_SECRET_KEY=your-secret-key
GITHUB_OAUTH_CLIENT_ID=your-github-client-id

# Redis
REDIS_HOST=localhost
REDIS_PORT=6380
```

## Prompt Templates

The system includes 4 different prompt templates:

- **v1.0** - Baseline EARS format guidelines
- **v1.1** - Enhanced with strict quality requirements
- **v1.2** - Compressed version (fewer tokens)
- **v2.0** - Few-shot learning with examples

## Quality Scoring

Generated user stories are automatically scored on:

- **EARS Compliance** (0-10) - Adherence to EARS format
- **Semantic Coherence** (0-10) - Logical flow and clarity
- **Specificity** (0-10) - Concrete vs vague requirements
- **Completeness** (0-10) - All necessary details included
- **Overall Quality** (0-10) - Combined weighted score

## Architecture

```
├── api/                    # FastAPI routes and schemas
├── auth/                   # Authentication and authorization
├── core/                   # Core configuration and database
├── services/               # Business logic services
│   ├── llm/               # LLM integration and prompt templates
│   └── user_stories/      # User story generation and quality scoring
├── repositories/          # Data access layer
├── clients/               # External service clients
└── tests/                 # Test suites
```

## Development

```bash
# Install development dependencies
pip install -r requirements-dev.txt

# Run tests
pytest

# Run with coverage
pytest --cov=. --cov-report=html

# Format code
black .
isort .

# Lint
flake8 .
mypy .
```

## Deployment

The application is containerized and ready for deployment:

```bash
# Build production image
docker build -f Dockerfile.backend -t sdlc-backend .

# Run in production
docker-compose -f docker-compose.prod.yml up -d
```

## Monitoring

- **Health Checks** - Multiple endpoints for service monitoring
- **MLflow Tracking** - Prompt performance and model metrics
- **Structured Logging** - JSON logs with correlation IDs
- **Circuit Breakers** - Automatic failure detection and recovery

## License

MIT License - see LICENSE file for details.