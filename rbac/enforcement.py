"""
Role-Based Access Control (RBAC) enforcement for FastAPI backend
Provides decorators, middleware, and utilities for permission validation
"""

from typing import List, Optional, Callable, Any
from functools import wraps
from fastapi import HTTPException, status, Depends
from sqlalchemy.orm import Session
import logging

from auth.auth import check_permission, get_required_role_for_phase
from core.models import User
from errors.error_handler import (
    AuthorizationError,
    ErrorCode,
)

logger = logging.getLogger(__name__)


# Role definitions
class UserRole:
    """User role constants"""
    ADMIN = "Admin"
    PM = "PM"
    ARCHITECT = "Architect"
    DEVELOPER = "Developer"
    QA = "QA"
    DEVOPS = "DevOps"
    SRE = "SRE"
    
    ALL_ROLES = [ADMIN, PM, ARCHITECT, DEVELOPER, QA, DEVOPS, SRE]


# Permission definitions
class Permission:
    """Permission constants for RBAC"""
    # Feature permissions
    CREATE_FEATURE = "create_feature"
    VIEW_FEATURE = "view_feature"
    DELETE_FEATURE = "delete_feature"
    
    # Review permissions
    REVIEW_PHASE = "review_phase"
    APPROVE_PHASE = "approve_phase"
    REQUEST_CHANGES = "request_changes"
    REGENERATE_ARTIFACT = "regenerate_artifact"
    
    # Settings permissions
    VIEW_SETTINGS = "view_settings"
    UPDATE_SETTINGS = "update_settings"
    MANAGE_USERS = "manage_users"
    MANAGE_ROLES = "manage_roles"
    
    # Admin permissions
    VIEW_AUDIT_LOG = "view_audit_log"
    MANAGE_SYSTEM = "manage_system"


# Role to permission mapping
ROLE_PERMISSIONS = {
    UserRole.ADMIN: [
        Permission.CREATE_FEATURE,
        Permission.VIEW_FEATURE,
        Permission.DELETE_FEATURE,
        Permission.REVIEW_PHASE,
        Permission.APPROVE_PHASE,
        Permission.REQUEST_CHANGES,
        Permission.REGENERATE_ARTIFACT,
        Permission.VIEW_SETTINGS,
        Permission.UPDATE_SETTINGS,
        Permission.MANAGE_USERS,
        Permission.MANAGE_ROLES,
        Permission.VIEW_AUDIT_LOG,
        Permission.MANAGE_SYSTEM,
    ],
    UserRole.PM: [
        Permission.CREATE_FEATURE,
        Permission.VIEW_FEATURE,
        Permission.REVIEW_PHASE,
        Permission.APPROVE_PHASE,
        Permission.REQUEST_CHANGES,
        Permission.REGENERATE_ARTIFACT,
    ],
    UserRole.ARCHITECT: [
        Permission.VIEW_FEATURE,
        Permission.REVIEW_PHASE,
        Permission.APPROVE_PHASE,
        Permission.REQUEST_CHANGES,
        Permission.REGENERATE_ARTIFACT,
    ],
    UserRole.DEVELOPER: [
        Permission.VIEW_FEATURE,
        Permission.REVIEW_PHASE,
        Permission.APPROVE_PHASE,
        Permission.REQUEST_CHANGES,
        Permission.REGENERATE_ARTIFACT,
    ],
    UserRole.QA: [
        Permission.VIEW_FEATURE,
        Permission.REVIEW_PHASE,
        Permission.APPROVE_PHASE,
        Permission.REQUEST_CHANGES,
        Permission.REGENERATE_ARTIFACT,
    ],
    UserRole.DEVOPS: [
        Permission.VIEW_FEATURE,
        Permission.REVIEW_PHASE,
        Permission.APPROVE_PHASE,
        Permission.REQUEST_CHANGES,
        Permission.REGENERATE_ARTIFACT,
    ],
    UserRole.SRE: [
        Permission.VIEW_FEATURE,
        Permission.REVIEW_PHASE,
        Permission.APPROVE_PHASE,
        Permission.REQUEST_CHANGES,
        Permission.REGENERATE_ARTIFACT,
    ],
}


def has_permission(user: User, permission: str) -> bool:
    """
    Check if user has a specific permission
    
    Args:
        user: User object
        permission: Permission to check
        
    Returns:
        True if user has permission, False otherwise
    """
    # Admin has all permissions
    if UserRole.ADMIN in user.roles:
        return True
    
    # Check if any of user's roles have the permission
    for role in user.roles:
        if role in ROLE_PERMISSIONS:
            if permission in ROLE_PERMISSIONS[role]:
                return True
    
    return False


def has_role(user: User, required_role: str) -> bool:
    """
    Check if user has a specific role
    
    Args:
        user: User object
        required_role: Role to check
        
    Returns:
        True if user has role, False otherwise
    """
    # Admin has all roles
    if UserRole.ADMIN in user.roles:
        return True
    
    return required_role in user.roles


def has_any_role(user: User, required_roles: List[str]) -> bool:
    """
    Check if user has any of the specified roles
    
    Args:
        user: User object
        required_roles: List of roles to check
        
    Returns:
        True if user has any of the roles, False otherwise
    """
    # Admin has all roles
    if UserRole.ADMIN in user.roles:
        return True
    
    for role in required_roles:
        if role in user.roles:
            return True
    
    return False


def has_all_roles(user: User, required_roles: List[str]) -> bool:
    """
    Check if user has all of the specified roles
    
    Args:
        user: User object
        required_roles: List of roles to check
        
    Returns:
        True if user has all roles, False otherwise
    """
    # Admin has all roles
    if UserRole.ADMIN in user.roles:
        return True
    
    for role in required_roles:
        if role not in user.roles:
            return False
    
    return True


def require_permission(permission: str) -> Callable:
    """
    Decorator to require a specific permission
    
    Args:
        permission: Permission to require
        
    Returns:
        Decorator function
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            # Extract current_user from kwargs
            current_user = kwargs.get("current_user")
            
            if not current_user:
                raise AuthorizationError(
                    message="User not authenticated",
                    error_code=ErrorCode.UNAUTHORIZED,
                )
            
            if not has_permission(current_user, permission):
                logger.warning(
                    f"User {current_user.user_id} denied permission {permission}"
                )
                raise AuthorizationError(
                    message=f"Permission denied: {permission}",
                    error_code=ErrorCode.INSUFFICIENT_PERMISSIONS,
                )
            
            return await func(*args, **kwargs)
        
        return wrapper
    
    return decorator


def require_role(required_role: str) -> Callable:
    """
    Decorator to require a specific role
    
    Args:
        required_role: Role to require
        
    Returns:
        Decorator function
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            # Extract current_user from kwargs
            current_user = kwargs.get("current_user")
            
            if not current_user:
                raise AuthorizationError(
                    message="User not authenticated",
                    error_code=ErrorCode.UNAUTHORIZED,
                )
            
            if not has_role(current_user, required_role):
                logger.warning(
                    f"User {current_user.user_id} denied role {required_role}"
                )
                raise AuthorizationError(
                    message=f"Role required: {required_role}",
                    error_code=ErrorCode.INSUFFICIENT_PERMISSIONS,
                )
            
            return await func(*args, **kwargs)
        
        return wrapper
    
    return decorator


def require_any_role(required_roles: List[str]) -> Callable:
    """
    Decorator to require any of the specified roles
    
    Args:
        required_roles: List of roles to require
        
    Returns:
        Decorator function
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            # Extract current_user from kwargs
            current_user = kwargs.get("current_user")
            
            if not current_user:
                raise AuthorizationError(
                    message="User not authenticated",
                    error_code=ErrorCode.UNAUTHORIZED,
                )
            
            if not has_any_role(current_user, required_roles):
                logger.warning(
                    f"User {current_user.user_id} denied roles {required_roles}"
                )
                raise AuthorizationError(
                    message=f"One of these roles required: {', '.join(required_roles)}",
                    error_code=ErrorCode.INSUFFICIENT_PERMISSIONS,
                )
            
            return await func(*args, **kwargs)
        
        return wrapper
    
    return decorator


def require_phase_reviewer(phase: int) -> Callable:
    """
    Decorator to require the appropriate role for reviewing a specific phase
    
    Args:
        phase: Phase number (1-7)
        
    Returns:
        Decorator function
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            # Extract current_user from kwargs
            current_user = kwargs.get("current_user")
            
            if not current_user:
                raise AuthorizationError(
                    message="User not authenticated",
                    error_code=ErrorCode.UNAUTHORIZED,
                )
            
            required_role = get_required_role_for_phase(phase)
            
            if not has_role(current_user, required_role):
                logger.warning(
                    f"User {current_user.user_id} denied phase {phase} review "
                    f"(requires {required_role})"
                )
                raise AuthorizationError(
                    message=f"Role required for phase {phase}: {required_role}",
                    error_code=ErrorCode.INSUFFICIENT_PERMISSIONS,
                )
            
            return await func(*args, **kwargs)
        
        return wrapper
    
    return decorator


class GitHubTeamsRoleMapper:
    """Maps GitHub Teams to user roles"""
    
    @staticmethod
    def map_github_teams_to_roles(github_teams: List[str]) -> List[str]:
        """
        Map GitHub Teams to user roles
        
        Args:
            github_teams: List of GitHub team names
            
        Returns:
            List of user roles
        """
        roles = []
        
        # Team to role mapping
        team_role_mapping = {
            "admins": UserRole.ADMIN,
            "product-managers": UserRole.PM,
            "architects": UserRole.ARCHITECT,
            "developers": UserRole.DEVELOPER,
            "qa-engineers": UserRole.QA,
            "devops-engineers": UserRole.DEVOPS,
            "sre-engineers": UserRole.SRE,
        }
        
        for team in github_teams:
            team_lower = team.lower()
            if team_lower in team_role_mapping:
                role = team_role_mapping[team_lower]
                if role not in roles:
                    roles.append(role)
        
        # If no roles mapped, default to empty list (user can still be assigned roles manually)
        return roles
    
    @staticmethod
    def get_github_teams_for_user(
        github_username: str,
        github_token: str
    ) -> List[str]:
        """
        Get GitHub teams for a user (requires GitHub API integration)
        
        Args:
            github_username: GitHub username
            github_token: GitHub API token
            
        Returns:
            List of GitHub team names
        """
        # This would require GitHub API integration
        # For now, return empty list - to be implemented with GitHub client
        logger.info(f"Getting GitHub teams for user {github_username}")
        return []


def validate_phase_access(
    user: User,
    phase: int,
    feature_owner_id: Optional[str] = None
) -> bool:
    """
    Validate if user can access a specific phase
    
    Args:
        user: User object
        phase: Phase number (1-7)
        feature_owner_id: Feature owner ID (optional, for owner-only checks)
        
    Returns:
        True if user can access phase, False otherwise
    """
    # Admin can access all phases
    if UserRole.ADMIN in user.roles:
        return True
    
    # Get required role for phase
    required_role = get_required_role_for_phase(phase)
    
    # Check if user has required role
    if required_role not in user.roles:
        return False
    
    return True


def validate_feature_access(
    user: User,
    feature_owner_id: str,
    require_owner: bool = False
) -> bool:
    """
    Validate if user can access a feature
    
    Args:
        user: User object
        feature_owner_id: Feature owner ID
        require_owner: If True, user must be the owner or admin
        
    Returns:
        True if user can access feature, False otherwise
    """
    # Admin can access all features
    if UserRole.ADMIN in user.roles:
        return True
    
    # If owner check required, user must be the owner
    if require_owner:
        return user.user_id == feature_owner_id
    
    # Otherwise, user can access if they have any valid role
    return len(user.roles) > 0
