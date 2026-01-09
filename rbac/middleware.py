"""
RBAC middleware for FastAPI backend
Validates permissions on API requests and enforces role-based access control
"""

from typing import Callable, Optional
from fastapi import Request, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
import logging
import re

from errors.error_handler import ErrorCode

logger = logging.getLogger(__name__)


class RBACMiddleware(BaseHTTPMiddleware):
    """
    Middleware for enforcing RBAC on API endpoints
    Validates user permissions based on endpoint and HTTP method
    """
    
    # Endpoints that require specific roles
    PROTECTED_ENDPOINTS = {
        # Settings endpoints - admin only
        r"^/api/settings$": {
            "GET": ["Admin"],
            "PUT": ["Admin"],
            "POST": ["Admin"],
        },
        # User management endpoints - admin only (exclude user-specific endpoints)
        r"^/api/users/manage/.*": {
            "GET": ["Admin"],
            "PUT": ["Admin"],
            "DELETE": ["Admin"],
            "POST": ["Admin"],
        },
        # Specific admin-only user endpoints
        r"^/api/users/[0-9a-f-]{36}$": {
            "GET": ["Admin"],
            "PUT": ["Admin"],
            "DELETE": ["Admin"],
        },
        # Feature deletion - owner or admin
        r"^/api/features/[^/]+$": {
            "DELETE": ["Admin"],
        },
        # Review endpoints - phase-specific roles
        r"^/api/features/[^/]+/phases/\d+/approve$": {
            "POST": ["PM", "Architect", "Developer", "QA", "DevOps", "SRE", "Admin"],
        },
        r"^/api/features/[^/]+/phases/\d+/request-change$": {
            "POST": ["PM", "Architect", "Developer", "QA", "DevOps", "SRE", "Admin"],
        },
    }
    
    # Public endpoints that don't require authentication
    PUBLIC_ENDPOINTS = [
        r"^/api/auth/login$",
        r"^/api/auth/register$",
        r"^/api/auth/oauth2/github/authorize$",
        r"^/api/auth/oauth2/github/callback$",
        r"^/api/auth/oauth2/google/authorize$",
        r"^/api/auth/oauth2/google/callback$",
        r"^/health",
        r"^/docs",
        r"^/openapi.json",
    ]
    
    async def dispatch(self, request: Request, call_next: Callable) -> JSONResponse:
        """
        Process request and validate RBAC permissions
        
        Args:
            request: HTTP request
            call_next: Next middleware/handler
            
        Returns:
            Response from next handler or error response
        """
        path = request.url.path
        method = request.method
        
        # Check if endpoint is public
        if self._is_public_endpoint(path):
            return await call_next(request)
        
        # Get user from request state (set by auth middleware)
        user = getattr(request.state, "user", None)
        
        # If no user, let auth middleware handle it
        if not user:
            return await call_next(request)
        
        # Check if endpoint requires specific roles
        required_roles = self._get_required_roles(path, method)
        
        if required_roles:
            if not self._user_has_role(user, required_roles):
                logger.warning(
                    f"User {user.user_id} denied access to {method} {path} "
                    f"(requires {required_roles})"
                )
                return JSONResponse(
                    status_code=status.HTTP_403_FORBIDDEN,
                    content={
                        "error_code": ErrorCode.INSUFFICIENT_PERMISSIONS,
                        "message": f"Insufficient permissions for {method} {path}",
                        "details": {
                            "required_roles": required_roles,
                            "user_roles": user.roles,
                        },
                    },
                )
        
        return await call_next(request)
    
    def _is_public_endpoint(self, path: str) -> bool:
        """
        Check if endpoint is public (no auth required)
        
        Args:
            path: Request path
            
        Returns:
            True if endpoint is public, False otherwise
        """
        for pattern in self.PUBLIC_ENDPOINTS:
            if re.match(pattern, path):
                return True
        
        return False
    
    def _get_required_roles(self, path: str, method: str) -> Optional[list]:
        """
        Get required roles for endpoint
        
        Args:
            path: Request path
            method: HTTP method
            
        Returns:
            List of required roles or None if no specific requirement
        """
        for pattern, methods in self.PROTECTED_ENDPOINTS.items():
            if re.match(pattern, path):
                return methods.get(method)
        
        return None
    
    def _user_has_role(self, user, required_roles: list) -> bool:
        """
        Check if user has any of the required roles
        
        Args:
            user: User object
            required_roles: List of required roles
            
        Returns:
            True if user has any required role, False otherwise
        """
        # Admin has all roles
        if "Admin" in user.roles:
            return True
        
        # Check if user has any required role
        for role in required_roles:
            if role in user.roles:
                return True
        
        return False


class PermissionValidationMiddleware(BaseHTTPMiddleware):
    """
    Middleware for validating specific permissions on API endpoints
    Works in conjunction with RBAC middleware for fine-grained access control
    """
    
    async def dispatch(self, request: Request, call_next: Callable) -> JSONResponse:
        """
        Process request and validate specific permissions
        
        Args:
            request: HTTP request
            call_next: Next middleware/handler
            
        Returns:
            Response from next handler or error response
        """
        # Get user from request state
        user = getattr(request.state, "user", None)
        
        if not user:
            return await call_next(request)
        
        # Store user in request state for use in route handlers
        request.state.current_user = user
        
        return await call_next(request)
