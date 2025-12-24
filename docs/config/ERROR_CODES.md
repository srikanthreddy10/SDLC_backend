# API Error Codes Reference

This document describes all standardized error codes used by the AI Feature Generator API.

## Error Response Format

All error responses follow this standardized format:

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

### Fields

- **error_id**: Unique identifier for this error instance (UUID). Use this for support reference.
- **error_code**: Machine-readable error code (see list below).
- **message**: Human-readable error message describing what went wrong.
- **details**: Optional object with additional context for debugging.
- **timestamp**: ISO 8601 timestamp when the error occurred.

## Error Codes by Category

### Authentication & Authorization (4xx)

| Code | HTTP Status | Description |
|------|-------------|-------------|
| `UNAUTHORIZED` | 401 | Authentication failed or credentials invalid |
| `INVALID_TOKEN` | 401 | JWT token format is invalid |
| `EXPIRED_TOKEN` | 401 | JWT token has expired |
| `FORBIDDEN` | 403 | User lacks permission for this action |
| `INSUFFICIENT_PERMISSIONS` | 403 | User role does not have required permissions |

**Example:**
```json
{
  "error_id": "550e8400-e29b-41d4-a716-446655440001",
  "error_code": "EXPIRED_TOKEN",
  "message": "Invalid or expired token",
  "timestamp": "2024-01-15T10:30:00Z"
}
```

### Validation Errors (4xx)

| Code | HTTP Status | Description |
|------|-------------|-------------|
| `VALIDATION_ERROR` | 400 | Request validation failed |
| `INVALID_REQUEST` | 400 | Request format or structure is invalid |
| `MISSING_REQUIRED_FIELD` | 400 | Required field is missing from request |
| `INVALID_FIELD_VALUE` | 400 | Field value does not meet validation requirements |

**Example:**
```json
{
  "error_id": "550e8400-e29b-41d4-a716-446655440002",
  "error_code": "VALIDATION_ERROR",
  "message": "Request validation failed",
  "details": {
    "validation_errors": [
      {
        "field": "name",
        "type": "value_error.missing",
        "message": "field required"
      }
    ]
  },
  "timestamp": "2024-01-15T10:30:00Z"
}
```

### Resource Errors (4xx)

| Code | HTTP Status | Description |
|------|-------------|-------------|
| `NOT_FOUND` | 404 | Resource not found |
| `RESOURCE_NOT_FOUND` | 404 | Generic resource not found |
| `FEATURE_NOT_FOUND` | 404 | Feature with given ID does not exist |
| `USER_NOT_FOUND` | 404 | User with given ID does not exist |
| `PHASE_NOT_FOUND` | 404 | Phase does not exist for feature |

**Example:**
```json
{
  "error_id": "550e8400-e29b-41d4-a716-446655440003",
  "error_code": "FEATURE_NOT_FOUND",
  "message": "Feature not found",
  "details": {
    "feature_id": "123e4567-e89b-12d3-a456-426614174000"
  },
  "timestamp": "2024-01-15T10:30:00Z"
}
```

### Conflict Errors (4xx)

| Code | HTTP Status | Description |
|------|-------------|-------------|
| `CONFLICT` | 409 | Resource conflict or state conflict |
| `DUPLICATE_RESOURCE` | 409 | Resource already exists |
| `PHASE_ALREADY_APPROVED` | 409 | Phase has already been approved |
| `INVALID_STATE_TRANSITION` | 409 | Cannot transition to requested state |

**Example:**
```json
{
  "error_id": "550e8400-e29b-41d4-a716-446655440004",
  "error_code": "PHASE_ALREADY_APPROVED",
  "message": "Phase has already been approved",
  "details": {
    "feature_id": "123e4567-e89b-12d3-a456-426614174000",
    "phase": 1
  },
  "timestamp": "2024-01-15T10:30:00Z"
}
```

### Rate Limiting (4xx)

| Code | HTTP Status | Description |
|------|-------------|-------------|
| `RATE_LIMIT_EXCEEDED` | 429 | Request rate limit exceeded |
| `TOO_MANY_REQUESTS` | 429 | Too many requests in short time period |

**Example:**
```json
{
  "error_id": "550e8400-e29b-41d4-a716-446655440005",
  "error_code": "RATE_LIMIT_EXCEEDED",
  "message": "Rate limit exceeded",
  "details": {
    "limit": 5,
    "window": "1 minute",
    "retry_after": 45
  },
  "timestamp": "2024-01-15T10:30:00Z"
}
```

### LLM Errors (5xx)

| Code | HTTP Status | Description |
|------|-------------|-------------|
| `LLM_ERROR` | 500 | Generic LLM provider error |
| `LLM_TIMEOUT` | 500 | LLM provider request timed out |
| `LLM_RATE_LIMIT` | 500 | LLM provider rate limit exceeded |
| `LLM_INVALID_RESPONSE` | 500 | LLM provider returned invalid response |

**Example:**
```json
{
  "error_id": "550e8400-e29b-41d4-a716-446655440006",
  "error_code": "LLM_TIMEOUT",
  "message": "LLM provider request timed out",
  "details": {
    "provider": "openai",
    "timeout_seconds": 60,
    "retry_count": 3
  },
  "timestamp": "2024-01-15T10:30:00Z"
}
```

### GitHub Errors (5xx)

| Code | HTTP Status | Description |
|------|-------------|-------------|
| `GITHUB_ERROR` | 500 | Generic GitHub API error |
| `GITHUB_API_ERROR` | 500 | GitHub API returned error |
| `GITHUB_AUTHENTICATION_ERROR` | 500 | GitHub authentication failed |
| `PR_CREATION_FAILED` | 500 | Failed to create pull request |
| `PR_MERGE_FAILED` | 500 | Failed to merge pull request |

**Example:**
```json
{
  "error_id": "550e8400-e29b-41d4-a716-446655440007",
  "error_code": "PR_CREATION_FAILED",
  "message": "Failed to create pull request",
  "details": {
    "repository": "org/repo",
    "branch": "feature/user-auth",
    "github_error": "Validation Failed: [...]"
  },
  "timestamp": "2024-01-15T10:30:00Z"
}
```

### Database Errors (5xx)

| Code | HTTP Status | Description |
|------|-------------|-------------|
| `DATABASE_ERROR` | 500 | Generic database error |
| `DATABASE_CONNECTION_ERROR` | 500 | Failed to connect to database |
| `TRANSACTION_FAILED` | 500 | Database transaction failed |

**Example:**
```json
{
  "error_id": "550e8400-e29b-41d4-a716-446655440008",
  "error_code": "DATABASE_CONNECTION_ERROR",
  "message": "Failed to connect to database",
  "details": {
    "host": "localhost",
    "port": 5432
  },
  "timestamp": "2024-01-15T10:30:00Z"
}
```

### Email Errors (5xx)

| Code | HTTP Status | Description |
|------|-------------|-------------|
| `EMAIL_ERROR` | 500 | Generic email service error |
| `EMAIL_SEND_FAILED` | 500 | Failed to send email |

**Example:**
```json
{
  "error_id": "550e8400-e29b-41d4-a716-446655440009",
  "error_code": "EMAIL_SEND_FAILED",
  "message": "Failed to send email",
  "details": {
    "recipient": "[email]",
    "reason": "Invalid email address"
  },
  "timestamp": "2024-01-15T10:30:00Z"
}
```

### Redis Errors (5xx)

| Code | HTTP Status | Description |
|------|-------------|-------------|
| `REDIS_ERROR` | 500 | Generic Redis error |
| `REDIS_CONNECTION_ERROR` | 500 | Failed to connect to Redis |

**Example:**
```json
{
  "error_id": "550e8400-e29b-41d4-a716-446655440010",
  "error_code": "REDIS_CONNECTION_ERROR",
  "message": "Failed to connect to Redis",
  "details": {
    "host": "localhost",
    "port": 6379
  },
  "timestamp": "2024-01-15T10:30:00Z"
}
```

### Service Errors (5xx)

| Code | HTTP Status | Description |
|------|-------------|-------------|
| `SERVICE_UNAVAILABLE` | 503 | Service is temporarily unavailable |
| `INTERNAL_SERVER_ERROR` | 500 | Unexpected internal server error |
| `OPERATION_FAILED` | 500 | Operation failed for unknown reason |

**Example:**
```json
{
  "error_id": "550e8400-e29b-41d4-a716-446655440011",
  "error_code": "SERVICE_UNAVAILABLE",
  "message": "Service unavailable",
  "details": {
    "service": "GitHub OAuth",
    "reason": "Maintenance"
  },
  "timestamp": "2024-01-15T10:30:00Z"
}
```

### Configuration Errors (5xx)

| Code | HTTP Status | Description |
|------|-------------|-------------|
| `CONFIGURATION_ERROR` | 500 | Configuration error |
| `INVALID_CONFIGURATION` | 500 | Configuration is invalid |
| `MISSING_CONFIGURATION` | 500 | Required configuration is missing |

**Example:**
```json
{
  "error_id": "550e8400-e29b-41d4-a716-446655440012",
  "error_code": "MISSING_CONFIGURATION",
  "message": "GitHub OAuth not configured",
  "details": {
    "missing_env_vars": ["GITHUB_OAUTH_CLIENT_ID", "GITHUB_OAUTH_CLIENT_SECRET"]
  },
  "timestamp": "2024-01-15T10:30:00Z"
}
```

## Error Handling Best Practices

### For API Clients

1. **Always check the error_code**: Use the machine-readable error code to determine how to handle the error, not the HTTP status code.

2. **Log the error_id**: When reporting issues to support, include the error_id for quick diagnosis.

3. **Implement retry logic**: For 5xx errors (except `SERVICE_UNAVAILABLE`), implement exponential backoff retry logic.

4. **Handle rate limiting**: For `RATE_LIMIT_EXCEEDED` errors, respect the `retry_after` value in details.

5. **Display user-friendly messages**: Use the `message` field to display to end users, not the raw error details.

### For API Developers

1. **Always include error_id**: Every error response must include a unique error_id.

2. **Use appropriate error codes**: Choose the most specific error code that matches the situation.

3. **Include helpful details**: Add context in the `details` field to help debugging (but never include sensitive data).

4. **Log with context**: Log errors with full context including request path, method, and user ID.

5. **Redact sensitive data**: Never include API keys, tokens, passwords, or other sensitive data in error responses or logs.

## OpenAPI Schema Integration

Error responses are documented in the OpenAPI schema with the following structure:

```yaml
responses:
  '400':
    description: Validation Error
    content:
      application/json:
        schema:
          $ref: '#/components/schemas/ErrorResponse'
  '401':
    description: Authentication Error
    content:
      application/json:
        schema:
          $ref: '#/components/schemas/ErrorResponse'
  '403':
    description: Authorization Error
    content:
      application/json:
        schema:
          $ref: '#/components/schemas/ErrorResponse'
  '404':
    description: Not Found Error
    content:
      application/json:
        schema:
          $ref: '#/components/schemas/ErrorResponse'
  '409':
    description: Conflict Error
    content:
      application/json:
        schema:
          $ref: '#/components/schemas/ErrorResponse'
  '429':
    description: Rate Limit Error
    content:
      application/json:
        schema:
          $ref: '#/components/schemas/ErrorResponse'
  '500':
    description: Internal Server Error
    content:
      application/json:
        schema:
          $ref: '#/components/schemas/ErrorResponse'
  '503':
    description: Service Unavailable Error
    content:
      application/json:
        schema:
          $ref: '#/components/schemas/ErrorResponse'
```

## Testing Error Responses

Example test cases for error handling:

```python
# Test validation error
response = client.post("/api/features", json={"name": ""})
assert response.status_code == 400
assert response.json()["error_code"] == "VALIDATION_ERROR"
assert "error_id" in response.json()

# Test authentication error
response = client.get("/api/features", headers={})
assert response.status_code == 401
assert response.json()["error_code"] == "UNAUTHORIZED"

# Test not found error
response = client.get("/api/features/invalid-id")
assert response.status_code == 404
assert response.json()["error_code"] == "FEATURE_NOT_FOUND"

# Test rate limit error
for i in range(6):
    response = client.post("/api/features", json={"name": f"Feature {i}", "description": "Test"})
assert response.status_code == 429
assert response.json()["error_code"] == "RATE_LIMIT_EXCEEDED"
```
