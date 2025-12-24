# RBAC Implementation Guide

## Overview

This document describes the Role-Based Access Control (RBAC) enforcement system implemented for the AI Feature Generator backend. The system provides comprehensive permission validation, role-based access control, and GitHub Teams integration.

## Architecture

### Components

1. **rbac_enforcement.py** - Core RBAC logic
   - Role definitions (Admin, PM, Architect, Developer, QA, DevOps, SRE)
   - Permission definitions and role-to-permission mappings
   - Permission checking functions
   - GitHub Teams role mapper

2. **rbac_middleware.py** - RBAC middleware for FastAPI
   - Endpoint-level permission validation
   - Public endpoint handling
   - Role-based access control middleware

3. **permission_validator.py** - Permission validation utilities
   - Operation-specific permission checks
   - Feature and phase access validation
   - Phase-specific reviewer role mapping

4. **auth.py** - Authentication and JWT management
   - JWT token generation and validation
   - Password hashing and verification
   - Token extraction from headers

5. **auth_routes.py** - Authentication API endpoints
   - Local credential login
   - GitHub OAuth flow
   - User role assignment (admin only)
   - Current user information retrieval

## Roles and Permissions

### Role Hierarchy

```
Admin (highest privilege)
├── PM (Product Manager)
├── Architect
├── Developer
├── QA (Quality Assurance)
├── DevOps
└── SRE (Site Reliability Engineer)
```

### Role-to-Permission Mapping

#### Admin
- All permissions (full system access)

#### PM (Product Manager)
- CREATE_FEATURE
- VIEW_FEATURE
- REVIEW_PHASE (Phase 1 - Requirements)
- APPROVE_PHASE (Phase 1)
- REQUEST_CHANGES (Phase 1)
- REGENERATE_ARTIFACT (Phase 1)

#### Architect
- VIEW_FEATURE
- REVIEW_PHASE (Phase 2 - Architecture)
- APPROVE_PHASE (Phase 2)
- REQUEST_CHANGES (Phase 2)
- REGENERATE_ARTIFACT (Phase 2)

#### Developer
- VIEW_FEATURE
- REVIEW_PHASE (Phase 3 - Implementation)
- APPROVE_PHASE (Phase 3)
- REQUEST_CHANGES (Phase 3)
- REGENERATE_ARTIFACT (Phase 3)

#### QA
- VIEW_FEATURE
- REVIEW_PHASE (Phase 4 - Test Generation)
- APPROVE_PHASE (Phase 4)
- REQUEST_CHANGES (Phase 4)
- REGENERATE_ARTIFACT (Phase 4)

#### DevOps
- VIEW_FEATURE
- REVIEW_PHASE (Phases 5-6 - CI/CD & Deployment)
- APPROVE_PHASE (Phases 5-6)
- REQUEST_CHANGES (Phases 5-6)
- REGENERATE_ARTIFACT (Phases 5-6)

#### SRE
- VIEW_FEATURE
- REVIEW_PHASE (Phase 7 - Monitoring & Ops)
- APPROVE_PHASE (Phase 7)
- REQUEST_CHANGES (Phase 7)
- REGENERATE_ARTIFACT (Phase 7)

### Permission Definitions

```python
Permission.CREATE_FEATURE          # Create new features
Permission.VIEW_FEATURE            # View feature details
Permission.DELETE_FEATURE          # Delete features (admin only)
Permission.REVIEW_PHASE            # Review phase artifacts
Permission.APPROVE_PHASE           # Approve phase artifacts
Permission.REQUEST_CHANGES         # Request changes on artifacts
Permission.REGENERATE_ARTIFACT     # Regenerate artifacts with feedback
Permission.VIEW_SETTINGS           # View system settings (admin only)
Permission.UPDATE_SETTINGS         # Update system settings (admin only)
Permission.MANAGE_USERS            # Manage user accounts (admin only)
Permission.MANAGE_ROLES            # Assign roles to users (admin only)
Permission.VIEW_AUDIT_LOG          # View audit logs (admin only)
Permission.MANAGE_SYSTEM           # Manage system configuration (admin only)
```

## Phase-to-Role Mapping

| Phase | Number | Required Role | Description |
|-------|--------|---------------|-------------|
| Requirements | 1 | PM | Product Manager reviews requirements |
| Architecture | 2 | Architect | Architect reviews design |
| Implementation | 3 | Developer | Developer reviews code skeleton |
| Test Generation | 4 | QA | QA reviews test suite |
| CI/CD Pipelines | 5 | DevOps | DevOps reviews CI/CD configuration |
| Deployment | 6 | DevOps | DevOps reviews deployment config |
| Monitoring & Ops | 7 | SRE | SRE reviews monitoring setup |

## GitHub Teams Integration

### Team-to-Role Mapping

The system automatically maps GitHub Teams to user roles:

```python
"admins"              → Admin
"product-managers"    → PM
"architects"          → Architect
"developers"          → Developer
"qa-engineers"        → QA
"devops-engineers"    → DevOps
"sre-engineers"       → SRE
```

### Usage

When a user logs in via GitHub OAuth, the system:
1. Retrieves the user's GitHub Teams
2. Maps teams to roles using `GitHubTeamsRoleMapper`
3. Stores roles in the User model
4. Uses roles for RBAC checks on subsequent requests

## API Endpoints and Permission Requirements

### Feature Management

```
POST /api/features
  Required: CREATE_FEATURE permission
  Roles: Admin, PM

GET /api/features
  Required: VIEW_FEATURE permission
  Roles: All authenticated users

GET /api/features/{feature_id}
  Required: VIEW_FEATURE permission
  Roles: All authenticated users

DELETE /api/features/{feature_id}
  Required: DELETE_FEATURE permission
  Roles: Admin only
```

### Phase Review

```
GET /api/features/{feature_id}/phases/{phase}
  Required: REVIEW_PHASE permission for specific phase
  Roles: Phase-specific reviewer role

POST /api/features/{feature_id}/phases/{phase}/approve
  Required: APPROVE_PHASE permission for specific phase
  Roles: Phase-specific reviewer role

POST /api/features/{feature_id}/phases/{phase}/request-change
  Required: REQUEST_CHANGES permission for specific phase
  Roles: Phase-specific reviewer role

POST /api/features/{feature_id}/phases/{phase}/regenerate
  Required: REGENERATE_ARTIFACT permission for specific phase
  Roles: Phase-specific reviewer role
```

### Settings Management

```
GET /api/settings
  Required: VIEW_SETTINGS permission
  Roles: Admin only

PUT /api/settings
  Required: UPDATE_SETTINGS permission
  Roles: Admin only
```

### User Management

```
POST /api/users/{user_id}/roles
  Required: MANAGE_ROLES permission
  Roles: Admin only
```

## Implementation Details

### Permission Checking

#### Basic Permission Check

```python
from rbac_enforcement import has_permission, Permission

if has_permission(user, Permission.CREATE_FEATURE):
    # User can create features
    pass
```

#### Role Checking

```python
from rbac_enforcement import has_role, UserRole

if has_role(user, UserRole.ADMIN):
    # User is admin
    pass
```

#### Phase-Specific Access

```python
from permission_validator import PhasePermissionValidator

if PhasePermissionValidator.can_review_phase(user, phase=2):
    # User can review phase 2 (Architecture)
    pass
```

### Middleware Integration

The RBAC middleware is integrated into the FastAPI application:

```python
from rbac_middleware import RBACMiddleware, PermissionValidationMiddleware

app.add_middleware(RBACMiddleware)
app.add_middleware(PermissionValidationMiddleware)
```

### Dependency Injection

Use FastAPI dependencies for permission validation:

```python
from auth_routes import get_current_user, get_admin_user
from fastapi import Depends

@app.post("/api/settings")
async def update_settings(
    admin_user: User = Depends(get_admin_user),
    db: Session = Depends(get_db)
):
    # Only admin users can reach this endpoint
    pass
```

### Permission Validation in Routes

```python
from permission_validator import PermissionValidator

@app.post("/api/features")
async def create_feature(
    request: FeatureCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    # Validate permission
    PermissionValidator.validate_feature_creation(current_user)
    
    # Create feature
    feature = Feature(...)
    db.add(feature)
    db.commit()
    
    return feature
```

## Testing

### Unit Tests

Run RBAC enforcement tests:

```bash
pytest apps/backend/test_rbac_enforcement.py -v
```

Run permission validator tests:

```bash
pytest apps/backend/test_permission_validator.py -v
```

### Test Coverage

- Role permission mappings
- Permission checking functions
- Phase access validation
- Feature access validation
- GitHub Teams role mapping
- Phase-specific reviewer roles

## Security Considerations

### Best Practices

1. **Always validate permissions** - Check permissions on every API endpoint
2. **Use admin role sparingly** - Limit admin role assignments
3. **Audit role changes** - Log all role assignments and changes
4. **Validate GitHub Teams** - Verify GitHub Teams before mapping to roles
5. **Encrypt credentials** - Store GitHub tokens and API keys securely
6. **Use HTTPS** - Always use HTTPS for API communication
7. **Implement rate limiting** - Prevent brute force attacks
8. **Monitor access** - Log all access attempts and permission denials

### Permission Denial Handling

When a user lacks required permissions:

1. Log the denial with user ID and required permission
2. Return HTTP 403 Forbidden response
3. Include error details in response body
4. Alert security team if suspicious patterns detected

## Troubleshooting

### User Cannot Access Feature

1. Check user roles: `SELECT roles FROM users WHERE user_id = ?`
2. Verify feature ownership or admin status
3. Check permission mappings in `ROLE_PERMISSIONS`
4. Review middleware configuration

### GitHub Teams Not Mapping

1. Verify GitHub Teams exist in organization
2. Check team name matches mapping (case-insensitive)
3. Verify GitHub OAuth token has team read permissions
4. Check `GitHubTeamsRoleMapper.map_github_teams_to_roles()` output

### Permission Denied Errors

1. Check user roles in database
2. Verify required permission for endpoint
3. Check role-to-permission mapping
4. Review middleware configuration
5. Check JWT token expiration

## Future Enhancements

1. **Dynamic role creation** - Allow custom roles
2. **Permission inheritance** - Implement role hierarchies
3. **Attribute-based access control** - Add ABAC support
4. **Fine-grained permissions** - Add resource-level permissions
5. **Permission delegation** - Allow users to delegate permissions
6. **Audit trail** - Enhanced logging of permission changes
7. **Multi-tenancy** - Support multiple organizations
8. **SSO integration** - Support SAML/OIDC providers

## References

- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)
- [FastAPI Security](https://fastapi.tiangolo.com/tutorial/security/)
- [JWT Best Practices](https://tools.ietf.org/html/rfc8725)
- [Role-Based Access Control](https://en.wikipedia.org/wiki/Role-based_access_control)
