# Authentication Setup Guide

## Quick Start

### 1. Environment Configuration

Copy `.env.example` to `.env` and configure:

```bash
# JWT Configuration
JWT_SECRET_KEY=your-secret-key-change-in-production
JWT_ALGORITHM=HS256
JWT_EXPIRATION_HOURS=24

# GitHub OAuth (optional)
GITHUB_OAUTH_CLIENT_ID=your_github_oauth_client_id
GITHUB_OAUTH_CLIENT_SECRET=your_github_oauth_client_secret
GITHUB_OAUTH_REDIRECT_URI=http://localhost:3000/auth/github/callback
```

### 2. Generate JWT Secret Key

```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

### 3. Create GitHub OAuth App (Optional)

1. Go to https://github.com/settings/developers
2. Click "New OAuth App"
3. Fill in:
   - Application name: "AI Feature Generator"
   - Homepage URL: "http://localhost:3000"
   - Authorization callback URL: "http://localhost:3000/auth/github/callback"
4. Copy Client ID and Client Secret to `.env`

### 4. Start the Application

```bash
# Install dependencies
pip install -r requirements.txt

# Run migrations
python init_db.py

# Start the server
uvicorn main:app --reload
```

## API Usage

### Local Login

```bash
# Login with email and password
curl -X POST http://localhost:8000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{
    "email": "user@example.com",
    "password": "password123"
  }'

# Response
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer",
  "expires_in": 86400,
  "user": {
    "user_id": "123e4567-e89b-12d3-a456-426614174000",
    "email": "user@example.com",
    "github_username": null,
    "roles": ["Developer"],
    "created_at": "2024-01-15T10:30:45.123456"
  }
}
```

### GitHub OAuth Login

```bash
# Step 1: Get authorization URL
curl http://localhost:8000/api/auth/github/authorize

# Response
{
  "authorization_url": "https://github.com/login/oauth/authorize?client_id=...",
  "state": "..."
}

# Step 2: User clicks link and authorizes on GitHub
# Step 3: GitHub redirects to callback URL with code

# Step 4: Exchange code for token
curl -X POST http://localhost:8000/api/auth/github/callback \
  -H "Content-Type: application/json" \
  -d '{
    "code": "...",
    "state": "..."
  }'

# Response (same as local login)
{
  "access_token": "...",
  "token_type": "bearer",
  "expires_in": 86400,
  "user": {...}
}
```

### Get Current User

```bash
curl http://localhost:8000/api/auth/me \
  -H "Authorization: Bearer <access_token>"

# Response
{
  "user_id": "123e4567-e89b-12d3-a456-426614174000",
  "email": "user@example.com",
  "github_username": "johndoe",
  "roles": ["Developer", "Architect"],
  "created_at": "2024-01-15T10:30:45.123456"
}
```

### Assign Roles (Admin Only)

```bash
curl -X POST http://localhost:8000/api/auth/users/{user_id}/roles \
  -H "Authorization: Bearer <admin_token>" \
  -H "Content-Type: application/json" \
  -d '{
    "roles": ["Architect", "Developer", "QA"]
  }'

# Response
{
  "user_id": "123e4567-e89b-12d3-a456-426614174000",
  "roles": ["Architect", "Developer", "QA"],
  "updated_at": "2024-01-15T10:35:20.654321"
}
```

### Logout

```bash
curl -X POST http://localhost:8000/api/auth/logout \
  -H "Authorization: Bearer <access_token>"

# Response
{
  "message": "Successfully logged out"
}
```

## Using Authenticated Endpoints

All protected endpoints require the `Authorization` header:

```bash
curl http://localhost:8000/api/features \
  -H "Authorization: Bearer <access_token>"
```

## User Roles

| Role | Purpose | Phases |
|------|---------|--------|
| PM | Product Manager | Phase 1 (Requirements) |
| Architect | System Architect | Phase 2 (Architecture) |
| Developer | Software Developer | Phase 3 (Implementation) |
| QA | Quality Assurance | Phase 4 (Tests) |
| DevOps | DevOps Engineer | Phases 5-6 (CI/CD, Deployment) |
| Security | Security Officer | All phases (policy review) |
| SRE | Site Reliability Engineer | Phase 7 (Monitoring) |
| Admin | Administrator | All phases (full access) |

## Health Checks

```bash
# Basic health check
curl http://localhost:8000/health

# Database connectivity
curl http://localhost:8000/health/db

# Redis connectivity
curl http://localhost:8000/health/redis

# Kubernetes liveness probe
curl http://localhost:8000/health/liveness

# Configuration validation
curl http://localhost:8000/health/config
```

## Logging

Logs are output in JSON format to stdout:

```json
{
  "timestamp": "2024-01-15T10:30:45.123456",
  "level": "INFO",
  "logger": "auth_routes",
  "message": "User authenticated successfully",
  "method": "POST",
  "path": "/api/auth/login",
  "status_code": 200
}
```

## Troubleshooting

### Invalid Token Error

```
{
  "detail": "Invalid or expired token"
}
```

**Solution:** 
- Check token hasn't expired (24 hours by default)
- Verify token format: `Authorization: Bearer <token>`
- Regenerate token by logging in again

### Missing Authorization Header

```
{
  "detail": "Missing authorization header"
}
```

**Solution:**
- Add `Authorization: Bearer <token>` header to request

### GitHub OAuth Not Configured

```
{
  "detail": "GitHub OAuth not configured"
}
```

**Solution:**
- Set `GITHUB_OAUTH_CLIENT_ID` and `GITHUB_OAUTH_CLIENT_SECRET` in `.env`
- Restart the application

### Invalid Credentials

```
{
  "detail": "Invalid email or password"
}
```

**Solution:**
- Verify email and password are correct
- Create new user if needed

## Security Best Practices

1. **JWT Secret Key:**
   - Generate a strong random key
   - Never commit to version control
   - Rotate periodically in production

2. **Token Storage (Frontend):**
   - Store in sessionStorage (cleared on browser close)
   - Or use httpOnly cookies (more secure)
   - Never store in localStorage for sensitive apps

3. **HTTPS:**
   - Always use HTTPS in production
   - Never send tokens over HTTP

4. **Token Expiration:**
   - Default 24 hours
   - Adjust based on security requirements
   - Implement refresh token flow for long-lived sessions

5. **Password Requirements:**
   - Enforce strong passwords
   - Minimum 8 characters
   - Mix of uppercase, lowercase, numbers, special chars

## Database Schema

### Users Table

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

## Testing

### Unit Tests

```python
# Test password hashing
from auth import hash_password, verify_password

hashed = hash_password("password123")
assert verify_password("password123", hashed)
assert not verify_password("wrong", hashed)

# Test token creation
from auth import create_access_token, verify_token

token_response = create_access_token("user123", "user@example.com", ["Developer"])
token_data = verify_token(token_response.access_token)
assert token_data.user_id == "user123"
assert "Developer" in token_data.roles
```

### Integration Tests

```bash
# Test local login
pytest tests/test_auth_local.py

# Test GitHub OAuth
pytest tests/test_auth_github.py

# Test RBAC
pytest tests/test_rbac.py
```

## Next Steps

1. **Frontend Integration:**
   - Implement login form
   - Store JWT token
   - Add Authorization header to API calls

2. **Settings UI:**
   - Create admin panel
   - Implement role assignment UI

3. **Advanced Features:**
   - Implement refresh token flow
   - Add multi-factor authentication
   - Implement session management

## Support

For issues or questions:
1. Check logs: `docker logs <container_id>`
2. Verify configuration: `curl http://localhost:8000/health/config`
3. Check database: `psql -U postgres -d ai_feature_generator`
