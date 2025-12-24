# Comprehensive Error Handling Guide

## Overview

This guide documents the comprehensive error handling system implemented for the AI Feature Generator backend. The system provides:

1. **Standardized Error Responses** - Consistent error format across all API endpoints
2. **Error Context Management** - Rich context for debugging and monitoring
3. **Error Tracking & Metrics** - Track error patterns and trends
4. **Sensitive Data Redaction** - Automatic redaction of sensitive information in logs
5. **Error Recovery** - Retry logic and graceful degradation
6. **Operation Logging** - Track operation lifecycle with timing and context

## Architecture

### Core Components

#### 1. error_handler.py
Provides the foundation for error handling:
- **ErrorCode** enum: Standardized error codes for all error types
- **ErrorResponse** model: Pydantic model for API error responses
- **APIError** base exception: Custom exception with error ID generation
- **Specialized exceptions**: ValidationError, AuthenticationError, NotFoundError, etc.
- **Utility functions**: log_error(), redact_sensitive_data()

#### 2. error_middleware.py
FastAPI middleware for catching and handling exceptions:
- **ErrorHandlingMiddleware**: Catches all exceptions and returns standardized responses
- **http_exception_handler**: Converts HTTPException to APIError
- Automatic error ID generation and logging

#### 3. error_context.py
Enhanced error context and logging utilities:
- **ErrorContext**: Data class for error context information
- **ErrorContextManager**: Manages error contexts
- **Context managers**: error_handler(), llm_error_handler(), github_error_handler(), etc.
- **Operation logging**: log_operation_start(), log_operation_complete(), log_operation_error()

#### 4. error_tracking.py
Error tracking and monitoring:
- **ErrorTracker**: Tracks error occurrences and metrics
- **ErrorMetric**: Stores error statistics
- **ErrorReport**: Generates error reports
- **ErrorCategory**: Categorizes errors by type

#### 5. error_utils.py
Utility functions for error handling:
- **@with_error_handling**: Decorator for comprehensive error handling
- **safe_execute()**: Safely execute functions with error handling
- **should_retry()**: Determine if operation should be retried
- **get_retry_delay()**: Calculate exponential backoff delay

#### 6. logging_config.py
Structured logging configuration:
- **JSONFormatter**: Custom JSON formatter for structured logs
- **DatabaseLogHandler**: Optional logging to PostgreSQL
- **RequestLoggingMiddleware**: Logs all API requests and responses
- **setup_logging()**: Configure logging system

## Error Codes

### Authentication & Authorization (4xx)
- `UNAUTHORIZED` - Authentication failed
- `INVALID_TOKEN` - JWT token is invalid
- `EXPIRED_TOKEN` - JWT token has expired
- `FORBIDDEN` - Access denied
- `INSUFFICIENT_PERMISSIONS` - User lacks required permissions

### Validation Errors (4xx)
- `VALIDATION_ERROR` - Request validation failed
- `INVALID_REQUEST` - Invalid request format
- `MISSING_REQUIRED_FIELD` - Required field is missing
- `INVALID_FIELD_VALUE` - Field value is invalid

### Resource Errors (4xx)
- `NOT_FOUND` - Resource not found
- `RESOURCE_NOT_FOUND` - Specific resource not found
- `FEATURE_NOT_FOUND` - Feature not found
- `USER_NOT_FOUND` - User not found
- `PHASE_NOT_FOUND` - Phase not found

### Conflict Errors (4xx)
- `CONFLICT` - Resource conflict
- `DUPLICATE_RESOURCE` - Resource already exists
- `PHASE_ALREADY_APPROVED` - Phase already approved
- `INVALID_STATE_TRANSITION` - Invalid state transition

### Rate Limiting (4xx)
- `RATE_LIMIT_EXCEEDED` - Rate limit exceeded
- `TOO_MANY_REQUESTS` - Too many requests

### LLM Errors (5xx)
- `LLM_ERROR` - General LLM error
- `LLM_TIMEOUT` - LLM call timeout
- `LLM_RATE_LIMIT` - LLM rate limit exceeded
- `LLM_INVALID_RESPONSE` - LLM returned invalid response

### GitHub Errors (5xx)
- `GITHUB_ERROR` - General GitHub error
- `GITHUB_API_ERROR` - GitHub API error
- `GITHUB_AUTHENTICATION_ERROR` - GitHub authentication failed
- `PR_CREATION_FAILED` - PR creation failed
- `PR_MERGE_FAILED` - PR merge failed

### Database Errors (5xx)
- `DATABASE_ERROR` - General database error
- `DATABASE_CONNECTION_ERROR` - Database connection failed
- `TRANSACTION_FAILED` - Database transaction failed

### Service Errors (5xx)
- `SERVICE_UNAVAILABLE` - Service unavailable
- `INTERNAL_SERVER_ERROR` - Internal server error
- `OPERATION_FAILED` - Operation failed

## Usage Examples

### 1. Basic Error Handling

```python
from error_handler import APIError, ErrorCode, ValidationError

# Raise validation error
if not name:
    raise ValidationError(
        message="Feature name is required",
        details={"field": "name"}
    )

# Raise custom error
if not feature:
    raise APIError(
        error_code=ErrorCode.FEATURE_NOT_FOUND,
        message="Feature not found",
        status_code=404,
        details={"feature_id": feature_id}
    )
```

### 2. Context Manager for Error Handling

```python
from error_context import error_handler, ErrorSeverity
from error_handler import ErrorCode

# Basic error handler
with error_handler(
    operation_name="create_feature",
    error_code=ErrorCode.OPERATION_FAILED,
    severity=ErrorSeverity.HIGH,
) as context:
    # Your code here
    feature = create_feature(name, description)
    # If exception occurs, it's automatically logged and converted to APIError
```

### 3. Specialized Error Handlers

```python
from error_context import llm_error_handler, github_error_handler

# LLM error handler
with llm_error_handler(provider="openai", max_tokens=2000):
    response = llm.generate(prompt)

# GitHub error handler
with github_error_handler(
    operation="create_pr",
    repo="my-repo",
    branch="feature-branch"
):
    pr = github.create_pull_request(...)
```

### 4. Decorator for Error Handling

```python
from error_utils import with_error_handling
from error_handler import ErrorCode

@with_error_handling(
    operation_name="generate_artifact",
    error_code=ErrorCode.LLM_ERROR,
    track_metrics=True
)
def generate_artifact(feature_id: str) -> str:
    # Your code here
    return artifact
```

### 5. Safe Execution

```python
from error_utils import safe_execute

# Execute function safely with default return value
result = safe_execute(
    func=some_function,
    arg1="value1",
    operation_name="some_operation",
    default_return=None
)
```

### 6. Operation Logging

```python
from error_context import (
    log_operation_start,
    log_operation_complete,
    log_operation_error
)

operation_id = log_operation_start("process_feature")

try:
    # Your code here
    process_feature(feature_id)
    
    log_operation_complete(
        operation_id,
        "process_feature",
        duration_ms=1234.5
    )
except Exception as e:
    error_id = log_operation_error(
        operation_id,
        "process_feature",
        e,
        context_data={"feature_id": feature_id}
    )
```

### 7. Error Tracking

```python
from error_tracking import (
    track_error,
    get_error_report,
    get_top_errors,
    get_error_rate
)
from error_handler import ErrorCode

# Track error
track_error(ErrorCode.LLM_TIMEOUT, duration_ms=5000)

# Get error report
report = get_error_report()
print(f"Total errors: {report.total_errors}")
print(f"Error rate: {report.error_rate_per_minute} errors/min")

# Get top errors
top_errors = get_top_errors(limit=10)
for error_code, count in top_errors:
    print(f"{error_code}: {count} occurrences")
```

### 8. Retry Logic

```python
from error_utils import should_retry, get_retry_delay
import time

max_attempts = 3
attempt = 0

while attempt < max_attempts:
    try:
        result = call_external_api()
        break
    except Exception as e:
        if should_retry(e, attempt, max_attempts):
            delay = get_retry_delay(attempt, base_delay=1.0, max_delay=60.0)
            print(f"Retrying in {delay} seconds...")
            time.sleep(delay)
            attempt += 1
        else:
            raise
```

## Error Response Format

All API errors return a standardized response:

```json
{
  "error_id": "550e8400-e29b-41d4-a716-446655440000",
  "error_code": "VALIDATION_ERROR",
  "message": "Invalid request: missing required field 'name'",
  "details": {
    "field": "name",
    "reason": "required"
  },
  "timestamp": "2024-01-15T10:30:00Z"
}
```

### Response Fields

- **error_id**: Unique identifier for the error (UUID) - use for support reference
- **error_code**: Machine-readable error code
- **message**: Human-readable error message
- **details**: Additional error details for debugging (optional)
- **timestamp**: ISO 8601 timestamp when error occurred

## Sensitive Data Redaction

The system automatically redacts sensitive data from logs:

```python
from error_handler import redact_sensitive_data

data = {
    "username": "john",
    "password": "secret123",
    "api_key": "key123",
}

redacted = redact_sensitive_data(data)
# Result: {"username": "john", "password": "[REDACTED]", "api_key": "[REDACTED]"}
```

Redacted fields:
- password
- token
- api_key
- secret
- credential
- github_token
- llm_api_key
- email_password
- authorization

## Error Logging

Errors are logged with full context:

```json
{
  "timestamp": "2024-01-15T10:30:00Z",
  "level": "ERROR",
  "logger": "feature_routes",
  "message": "Error creating feature",
  "error_id": "550e8400-e29b-41d4-a716-446655440000",
  "error_type": "ValidationError",
  "context": {
    "operation": "create_feature",
    "feature_name": "User Authentication",
    "user_id": "user-123"
  },
  "exception": "Traceback..."
}
```

## Error Metrics

Track error patterns and trends:

```python
from error_tracking import get_error_tracker

tracker = get_error_tracker()

# Get all metrics
metrics = tracker.get_metrics()
for error_code, metric in metrics.items():
    print(f"{error_code}: {metric.count} occurrences")
    print(f"  Average duration: {metric.average_duration_ms}ms")
    print(f"  Last occurrence: {metric.last_occurrence}")

# Get metrics by category
by_category = tracker.get_metrics_by_category()
for category, metrics in by_category.items():
    print(f"{category}: {sum(m.count for m in metrics)} errors")

# Get error rate
rate = tracker.get_error_rate()
print(f"Error rate: {rate} errors/minute")
```

## Best Practices

### 1. Use Specific Error Codes
Always use the most specific error code available:

```python
# Good
raise NotFoundError(message="Feature not found")

# Avoid
raise APIError(
    error_code=ErrorCode.INTERNAL_SERVER_ERROR,
    message="Feature not found"
)
```

### 2. Include Context Data
Always include relevant context for debugging:

```python
# Good
raise ValidationError(
    message="Invalid feature name",
    details={
        "field": "name",
        "value": name,
        "reason": "must be 1-255 characters"
    }
)

# Avoid
raise ValidationError(message="Invalid input")
```

### 3. Use Context Managers
Use context managers for automatic error handling:

```python
# Good
with error_handler("create_feature"):
    feature = create_feature(...)

# Avoid
try:
    feature = create_feature(...)
except Exception as e:
    # Manual error handling
    pass
```

### 4. Track Metrics
Track error metrics for monitoring:

```python
# Good
with error_handler("llm_call"):
    response = llm.generate(prompt)
    # Metrics automatically tracked

# Avoid
response = llm.generate(prompt)  # No tracking
```

### 5. Redact Sensitive Data
Always redact sensitive data in logs:

```python
# Good
log_error(
    error,
    error_id,
    context={"api_key": "[REDACTED]"}
)

# Avoid
log_error(
    error,
    error_id,
    context={"api_key": "sk-1234567890"}
)
```

## Testing

Run the comprehensive error handling tests:

```bash
# Activate virtual environment
source .venv/Scripts/activate

# Run tests
python -m pytest apps/backend/test_error_handling.py -v

# Run with coverage
python -m pytest apps/backend/test_error_handling.py --cov=apps/backend --cov-report=html
```

## Integration with Existing Code

The error handling system is already integrated into:

1. **main.py** - ErrorHandlingMiddleware added to FastAPI app
2. **All route files** - Use APIError for error responses
3. **logging_config.py** - Structured JSON logging configured
4. **error_middleware.py** - Exception handling middleware

## Monitoring & Observability

### Error Dashboard Metrics

Track these metrics for system health:

1. **Total Errors** - Total number of errors in time window
2. **Error Rate** - Errors per minute
3. **Top Errors** - Most common error codes
4. **Error by Category** - Errors grouped by type (LLM, GitHub, Database, etc.)
5. **Error Duration** - Average duration of failed operations

### Alert Thresholds

Consider alerting on:

- Error rate > 10 errors/minute
- Specific error codes (LLM_TIMEOUT, GITHUB_ERROR, DATABASE_ERROR)
- Error rate spike (2x increase in 5 minutes)
- Specific error categories (all LLM errors, all GitHub errors)

## Troubleshooting

### Issue: Errors not being logged

**Solution**: Ensure logging is configured in main.py:
```python
setup_logging(
    log_level=settings.app.log_level,
    enable_json=True,
    enable_db_logging=False
)
```

### Issue: Sensitive data appearing in logs

**Solution**: Use redact_sensitive_data() or context managers:
```python
from error_handler import redact_sensitive_data

log_error(error, error_id, context=redact_sensitive_data(data))
```

### Issue: Error IDs not unique

**Solution**: Error IDs are automatically generated as UUIDs. If you need custom IDs:
```python
error = APIError(
    error_code=ErrorCode.VALIDATION_ERROR,
    message="Invalid input",
    error_id="custom-id-123"
)
```

## Requirements Coverage

This implementation satisfies the following requirements:

- **Requirement 10.1**: Error logging with full context (prompt, provider, timestamp)
- **Requirement 10.2**: GitHub API error handling with retries
- **Requirement 10.3**: Database error logging and notifications
- **Requirement 10.4**: User-friendly error messages with error IDs
- **Requirement 10.5**: Loading indicators during processing
- **Requirement 10.6**: Webhook retry mechanism with exponential backoff
- **Requirement 16.5**: Sensitive data redaction in logs

## Future Enhancements

1. **Error Analytics Dashboard** - Visualize error trends and patterns
2. **Automated Error Recovery** - Automatic recovery for specific error types
3. **Error Notifications** - Email/Slack alerts for critical errors
4. **Error Correlation** - Link related errors across services
5. **Error Prediction** - Predict errors before they occur
