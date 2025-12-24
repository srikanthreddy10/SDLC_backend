# Backend Configuration Guide

This document describes the FastAPI backend configuration system using `pydantic-settings`.

## Overview

The backend uses `pydantic-settings` for type-safe environment variable loading and validation. Configuration is organized into logical groups:

- **Database**: PostgreSQL connection and pooling
- **Redis**: Cache and distributed locks
- **GitHub**: Repository integration
- **LLM**: Language model provider configuration
- **ChromaDB**: Artifact embeddings
- **Pinecone**: Policy embeddings
- **Email**: Notification service
- **JWT**: Authentication tokens
- **n8n**: Orchestration webhooks
- **Application**: General app settings
- **Feature**: Feature-specific settings
- **Security**: Encryption and secrets
- **Monitoring**: Observability configuration

## Configuration Structure

### Main Settings Class

```python
from config import get_settings, validate_settings

# Get all settings
settings = get_settings()

# Access specific settings
db_url = settings.database.url
llm_provider = settings.llm.provider
email_from = settings.email.from_address

# Validate settings
result = validate_settings()
if not result['valid']:
    print("Configuration errors:", result['errors'])
```

### Individual Settings Classes

Each configuration group is a separate Pydantic model:

```python
from config import (
    DatabaseSettings,
    LLMSettings,
    EmailSettings,
    JWTSettings,
    # ... other settings classes
)

# Create individual settings
db = DatabaseSettings()
llm = LLMSettings()
email = EmailSettings()
```

## Environment Variables

All environment variables are loaded from the `.env` file. See the root `CONFIG.md` for a complete list of variables.

### Example `.env` File

```bash
# Database
DATABASE_URL=postgresql://postgres:postgres@postgres:5432/ai_feature_generator
DATABASE_POOL_MIN=5
DATABASE_POOL_MAX=20

# LLM
LLM_PROVIDER=openai
OPENAI_API_KEY=sk-...
OPENAI_MODEL=gpt-4

# Email
EMAIL_PROVIDER=sendgrid
SENDGRID_API_KEY=SG....
```

## Validation

### Automatic Validation

Configuration is validated automatically when settings are loaded:

```python
from config import get_settings

try:
    settings = get_settings()
except ValidationError as e:
    print("Configuration validation failed:", e)
```

### Manual Validation

You can also validate settings manually:

```python
from config import validate_settings

result = validate_settings()
print(f"Valid: {result['valid']}")
print(f"Errors: {result['errors']}")
print(f"Warnings: {result['warnings']}")
```

### Validation Rules

Each settings class has specific validation rules:

**DatabaseSettings:**
- `pool_min` must be >= 1
- `pool_max` must be >= `pool_min`

**LLMSettings:**
- `context_window_min`, `context_window_max`, `context_window_default` must be 1000-10000
- `context_window_default` must be between MIN and MAX
- `max_retries` must be 1-10

**EmailSettings:**
- `smtp_port` must be 1-65535

**JWTSettings:**
- `expiration_hours` must be 1-720 (30 days max)

**ChromaDBSettings:**
- `port` must be 1-65535

**MonitoringSettings:**
- `prometheus_port` must be 1-65535

### Required Settings

The following settings are always required:

- `DATABASE_URL`
- `REDIS_URL`

Conditional requirements:

- If `LLM_PROVIDER=openai`, `OPENAI_API_KEY` is required
- If `LLM_PROVIDER=anthropic`, `ANTHROPIC_API_KEY` is required
- If `EMAIL_PROVIDER=sendgrid`, `SENDGRID_API_KEY` is required
- If `EMAIL_PROVIDER=aws_ses`, AWS credentials are required
- If `EMAIL_PROVIDER=smtp`, SMTP configuration is required

Production requirements:

- `JWT_SECRET_KEY` must not be the default value
- `ENCRYPTION_KEY` must be set

## Usage in FastAPI

### In Main Application

```python
from fastapi import FastAPI
from config import get_settings, validate_settings

# Validate configuration on startup
validation_result = validate_settings()
if not validation_result['valid']:
    raise RuntimeError("Configuration validation failed")

# Get settings
settings = get_settings()

# Create FastAPI app
app = FastAPI(debug=settings.app.debug)

# Use settings in routes
@app.get("/config")
async def get_config():
    return {
        "llm_provider": settings.llm.provider,
        "email_provider": settings.email.provider,
    }
```

### In Dependencies

```python
from fastapi import Depends
from config import get_settings, Settings

async def get_db_url() -> str:
    settings = get_settings()
    return settings.database.url

@app.get("/db-info")
async def db_info(db_url: str = Depends(get_db_url)):
    return {"database_url": db_url}
```

### In Services

```python
from config import get_settings

class EmailService:
    def __init__(self):
        settings = get_settings()
        self.provider = settings.email.provider
        self.from_address = settings.email.from_address
        self.api_key = settings.email.sendgrid_api_key
    
    async def send_email(self, to: str, subject: str, body: str):
        # Use self.provider, self.from_address, self.api_key
        pass
```

## Testing

### Unit Tests

```python
import pytest
from config import DatabaseSettings, LLMSettings

def test_database_settings():
    db = DatabaseSettings(pool_min=5, pool_max=20)
    assert db.pool_min == 5
    assert db.pool_max == 20

def test_database_pool_validation():
    with pytest.raises(ValidationError):
        DatabaseSettings(pool_min=10, pool_max=5)
```

### Integration Tests

```python
import pytest
from config import get_settings, validate_settings

def test_settings_validation():
    result = validate_settings()
    assert isinstance(result, dict)
    assert "valid" in result
    assert "errors" in result
    assert "warnings" in result

def test_get_settings_singleton():
    settings1 = get_settings()
    settings2 = get_settings()
    assert settings1 is settings2
```

### Running Tests

```bash
# Run all tests
pytest

# Run specific test file
pytest test_config.py

# Run with verbose output
pytest -v

# Run with coverage
pytest --cov=config
```

## Best Practices

1. **Always validate on startup** - Check configuration before starting the application
2. **Use type hints** - Leverage Pydantic's type validation
3. **Document custom settings** - Add comments to `.env` for team members
4. **Use environment-specific configs** - Maintain separate `.env` files for dev/staging/prod
5. **Never commit secrets** - Use `.env.example` as a template
6. **Rotate secrets regularly** - Update API keys and encryption keys periodically
7. **Log configuration on startup** - Help with debugging configuration issues
8. **Use managed services** - Consider managed PostgreSQL, Redis, and email services in production

## Troubleshooting

### Configuration Validation Errors

**Error: "DATABASE_URL is required"**
```bash
# Check if DATABASE_URL is set
echo $DATABASE_URL

# Set it in .env
DATABASE_URL=postgresql://postgres:postgres@postgres:5432/ai_feature_generator
```

**Error: "OPENAI_API_KEY is required when LLM_PROVIDER=openai"**
```bash
# Check if OPENAI_API_KEY is set
echo $OPENAI_API_KEY

# Set it in .env
OPENAI_API_KEY=sk-...
```

### Configuration Warnings

**Warning: "GITHUB_TOKEN not configured"**
- GitHub integration will fail
- Generate a token at https://github.com/settings/tokens
- Set `GITHUB_TOKEN` in `.env`

**Warning: "SENDGRID_API_KEY not configured"**
- Email notifications will fail
- Get an API key at https://app.sendgrid.com/settings/api_keys
- Set `SENDGRID_API_KEY` in `.env`

## Advanced Configuration

### Custom Validators

You can add custom validators to settings classes:

```python
from pydantic import validator

class CustomSettings(BaseSettings):
    custom_value: str
    
    @validator('custom_value')
    def validate_custom_value(cls, v):
        if not v.startswith('prefix_'):
            raise ValueError('custom_value must start with prefix_')
        return v
```

### Environment-Specific Settings

```python
import os

class Settings(BaseSettings):
    debug: bool = Field(default=False)
    
    class Config:
        env_file = f".env.{os.getenv('ENV', 'development')}"
```

### Secrets Management

For production, consider using:

- AWS Secrets Manager
- HashiCorp Vault
- Azure Key Vault
- Google Secret Manager

```python
import boto3

def get_secret(secret_name: str) -> str:
    client = boto3.client('secretsmanager')
    response = client.get_secret_value(SecretId=secret_name)
    return response['SecretString']

# Use in settings
class Settings(BaseSettings):
    api_key: str = Field(default_factory=lambda: get_secret('api-key'))
```

## References

- [Pydantic Settings Documentation](https://docs.pydantic.dev/latest/concepts/pydantic_settings/)
- [Environment Variables in Python](https://docs.python.org/3/library/os.html#os.environ)
- [12 Factor App - Configuration](https://12factor.net/config)
- [FastAPI Configuration](https://fastapi.tiangolo.com/advanced/settings/)
