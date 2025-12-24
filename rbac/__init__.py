"""
Role-Based Access Control (RBAC) module for FastAPI backend
Provides role definitions, permission checking, middleware, and validation utilities
"""

from rbac.enforcement import (
    UserRole,
    Permission,
    ROLE_PERMISSIONS,
    has_permission,
    has_role,
    has_any_role,
    has_all_roles,
    validate_phase_access,
    validate_feature_access,
    GitHubTeamsRoleMapper,
    require_permission,
    require_role,
    require_any_role,
    require_phase_reviewer,
)
from rbac.middleware import RBACMiddleware, PermissionValidationMiddleware
from rbac.validator import (
    PermissionValidator,
    PhasePermissionValidator,
)

__all__ = [
    "UserRole",
    "Permission",
    "ROLE_PERMISSIONS",
    "has_permission",
    "has_role",
    "has_any_role",
    "has_all_roles",
    "validate_phase_access",
    "validate_feature_access",
    "GitHubTeamsRoleMapper",
    "require_permission",
    "require_role",
    "require_any_role",
    "require_phase_reviewer",
    "RBACMiddleware",
    "PermissionValidationMiddleware",
    "PermissionValidator",
    "PhasePermissionValidator",
]
