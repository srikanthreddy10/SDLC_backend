"""
Permission validation utilities for RBAC enforcement
Provides functions for checking permissions on specific resources and operations
"""

from typing import Optional, List
from sqlalchemy.orm import Session
import logging

from core.models import User, Feature
from rbac.enforcement import (
    UserRole,
    Permission,
    has_permission,
    has_role,
    validate_phase_access,
    validate_feature_access,
)
from errors.error_handler import (
    AuthorizationError,
    ForbiddenError,
    NotFoundError,
    ErrorCode,
)

logger = logging.getLogger(__name__)


class PermissionValidator:
    """Validates user permissions for specific operations"""
    
    @staticmethod
    def validate_feature_creation(user: User) -> None:
        """
        Validate user can create features
        
        Args:
            user: User object
            
        Raises:
            AuthorizationError: If user lacks permission
        """
        if not has_permission(user, Permission.CREATE_FEATURE):
            logger.warning(f"User {user.user_id} denied feature creation")
            raise AuthorizationError(
                message="Permission denied: cannot create features",
                error_code=ErrorCode.INSUFFICIENT_PERMISSIONS,
            )
    
    @staticmethod
    def validate_feature_view(
        user: User,
        feature: Feature,
        db: Session
    ) -> None:
        """
        Validate user can view a feature
        
        Args:
            user: User object
            feature: Feature object
            db: Database session
            
        Raises:
            AuthorizationError: If user lacks permission
            NotFoundError: If feature not found
        """
        if not feature:
            raise NotFoundError(
                message="Feature not found",
                error_code=ErrorCode.FEATURE_NOT_FOUND,
            )
        
        # Admin can view all features
        if UserRole.ADMIN in user.roles:
            return
        
        # Owner can view their own features
        if feature.owner_id == user.user_id:
            return
        
        # Other users need explicit permission
        if not has_permission(user, Permission.VIEW_FEATURE):
            logger.warning(
                f"User {user.user_id} denied view access to feature {feature.feature_id}"
            )
            raise AuthorizationError(
                message="Permission denied: cannot view this feature",
                error_code=ErrorCode.INSUFFICIENT_PERMISSIONS,
            )
    
    @staticmethod
    def validate_feature_deletion(
        user: User,
        feature: Feature
    ) -> None:
        """
        Validate user can delete a feature
        
        Args:
            user: User object
            feature: Feature object
            
        Raises:
            AuthorizationError: If user lacks permission
        """
        if not has_permission(user, Permission.DELETE_FEATURE):
            logger.warning(
                f"User {user.user_id} denied deletion of feature {feature.feature_id}"
            )
            raise AuthorizationError(
                message="Permission denied: cannot delete features",
                error_code=ErrorCode.INSUFFICIENT_PERMISSIONS,
            )
        
        # Only owner or admin can delete
        if feature.owner_id != user.user_id and UserRole.ADMIN not in user.roles:
            logger.warning(
                f"User {user.user_id} denied deletion of feature {feature.feature_id} "
                f"(not owner)"
            )
            raise ForbiddenError(
                message="You can only delete your own features",
                error_code=ErrorCode.INSUFFICIENT_PERMISSIONS,
            )
    
    @staticmethod
    def validate_phase_review(
        user: User,
        feature: Feature,
        phase: int
    ) -> None:
        """
        Validate user can review a specific phase
        
        Args:
            user: User object
            feature: Feature object
            phase: Phase number (1-7)
            
        Raises:
            AuthorizationError: If user lacks permission
        """
        if not has_permission(user, Permission.REVIEW_PHASE):
            logger.warning(
                f"User {user.user_id} denied review of phase {phase} "
                f"for feature {feature.feature_id}"
            )
            raise AuthorizationError(
                message="Permission denied: cannot review phases",
                error_code=ErrorCode.INSUFFICIENT_PERMISSIONS,
            )
        
        # Validate phase-specific access
        if not validate_phase_access(user, phase):
            logger.warning(
                f"User {user.user_id} denied access to phase {phase} "
                f"(insufficient role)"
            )
            raise AuthorizationError(
                message=f"You do not have permission to review phase {phase}",
                error_code=ErrorCode.INSUFFICIENT_PERMISSIONS,
            )
    
    @staticmethod
    def validate_phase_approval(
        user: User,
        feature: Feature,
        phase: int
    ) -> None:
        """
        Validate user can approve a phase
        
        Args:
            user: User object
            feature: Feature object
            phase: Phase number (1-7)
            
        Raises:
            AuthorizationError: If user lacks permission
        """
        if not has_permission(user, Permission.APPROVE_PHASE):
            logger.warning(
                f"User {user.user_id} denied approval of phase {phase} "
                f"for feature {feature.feature_id}"
            )
            raise AuthorizationError(
                message="Permission denied: cannot approve phases",
                error_code=ErrorCode.INSUFFICIENT_PERMISSIONS,
            )
        
        # Validate phase-specific access
        if not validate_phase_access(user, phase):
            logger.warning(
                f"User {user.user_id} denied approval of phase {phase} "
                f"(insufficient role)"
            )
            raise AuthorizationError(
                message=f"You do not have permission to approve phase {phase}",
                error_code=ErrorCode.INSUFFICIENT_PERMISSIONS,
            )
    
    @staticmethod
    def validate_request_changes(
        user: User,
        feature: Feature,
        phase: int
    ) -> None:
        """
        Validate user can request changes on a phase
        
        Args:
            user: User object
            feature: Feature object
            phase: Phase number (1-7)
            
        Raises:
            AuthorizationError: If user lacks permission
        """
        if not has_permission(user, Permission.REQUEST_CHANGES):
            logger.warning(
                f"User {user.user_id} denied request changes on phase {phase} "
                f"for feature {feature.feature_id}"
            )
            raise AuthorizationError(
                message="Permission denied: cannot request changes",
                error_code=ErrorCode.INSUFFICIENT_PERMISSIONS,
            )
        
        # Validate phase-specific access
        if not validate_phase_access(user, phase):
            logger.warning(
                f"User {user.user_id} denied request changes on phase {phase} "
                f"(insufficient role)"
            )
            raise AuthorizationError(
                message=f"You do not have permission to request changes on phase {phase}",
                error_code=ErrorCode.INSUFFICIENT_PERMISSIONS,
            )
    
    @staticmethod
    def validate_regenerate_artifact(
        user: User,
        feature: Feature,
        phase: int
    ) -> None:
        """
        Validate user can regenerate an artifact
        
        Args:
            user: User object
            feature: Feature object
            phase: Phase number (1-7)
            
        Raises:
            AuthorizationError: If user lacks permission
        """
        if not has_permission(user, Permission.REGENERATE_ARTIFACT):
            logger.warning(
                f"User {user.user_id} denied regeneration of phase {phase} "
                f"for feature {feature.feature_id}"
            )
            raise AuthorizationError(
                message="Permission denied: cannot regenerate artifacts",
                error_code=ErrorCode.INSUFFICIENT_PERMISSIONS,
            )
        
        # Validate phase-specific access
        if not validate_phase_access(user, phase):
            logger.warning(
                f"User {user.user_id} denied regeneration of phase {phase} "
                f"(insufficient role)"
            )
            raise AuthorizationError(
                message=f"You do not have permission to regenerate phase {phase}",
                error_code=ErrorCode.INSUFFICIENT_PERMISSIONS,
            )
    
    @staticmethod
    def validate_settings_view(user: User) -> None:
        """
        Validate user can view settings
        
        Args:
            user: User object
            
        Raises:
            AuthorizationError: If user lacks permission
        """
        if not has_permission(user, Permission.VIEW_SETTINGS):
            logger.warning(f"User {user.user_id} denied settings view")
            raise AuthorizationError(
                message="Permission denied: cannot view settings",
                error_code=ErrorCode.INSUFFICIENT_PERMISSIONS,
            )
    
    @staticmethod
    def validate_settings_update(user: User) -> None:
        """
        Validate user can update settings
        
        Args:
            user: User object
            
        Raises:
            AuthorizationError: If user lacks permission
        """
        if not has_permission(user, Permission.UPDATE_SETTINGS):
            logger.warning(f"User {user.user_id} denied settings update")
            raise AuthorizationError(
                message="Permission denied: cannot update settings",
                error_code=ErrorCode.INSUFFICIENT_PERMISSIONS,
            )
    
    @staticmethod
    def validate_user_management(user: User) -> None:
        """
        Validate user can manage other users
        
        Args:
            user: User object
            
        Raises:
            AuthorizationError: If user lacks permission
        """
        if not has_permission(user, Permission.MANAGE_USERS):
            logger.warning(f"User {user.user_id} denied user management")
            raise AuthorizationError(
                message="Permission denied: cannot manage users",
                error_code=ErrorCode.INSUFFICIENT_PERMISSIONS,
            )
    
    @staticmethod
    def validate_role_management(user: User) -> None:
        """
        Validate user can manage roles
        
        Args:
            user: User object
            
        Raises:
            AuthorizationError: If user lacks permission
        """
        if not has_permission(user, Permission.MANAGE_ROLES):
            logger.warning(f"User {user.user_id} denied role management")
            raise AuthorizationError(
                message="Permission denied: cannot manage roles",
                error_code=ErrorCode.INSUFFICIENT_PERMISSIONS,
            )
    
    @staticmethod
    def validate_audit_log_view(user: User) -> None:
        """
        Validate user can view audit logs
        
        Args:
            user: User object
            
        Raises:
            AuthorizationError: If user lacks permission
        """
        if not has_permission(user, Permission.VIEW_AUDIT_LOG):
            logger.warning(f"User {user.user_id} denied audit log view")
            raise AuthorizationError(
                message="Permission denied: cannot view audit logs",
                error_code=ErrorCode.INSUFFICIENT_PERMISSIONS,
            )
    
    @staticmethod
    def validate_system_management(user: User) -> None:
        """
        Validate user can manage system
        
        Args:
            user: User object
            
        Raises:
            AuthorizationError: If user lacks permission
        """
        if not has_permission(user, Permission.MANAGE_SYSTEM):
            logger.warning(f"User {user.user_id} denied system management")
            raise AuthorizationError(
                message="Permission denied: cannot manage system",
                error_code=ErrorCode.INSUFFICIENT_PERMISSIONS,
            )


class PhasePermissionValidator:
    """Validates phase-specific permissions"""
    
    @staticmethod
    def get_phase_reviewer_role(phase: int) -> str:
        """
        Get the required reviewer role for a phase
        
        Args:
            phase: Phase number (1-7)
            
        Returns:
            Required role name
        """
        phase_role_mapping = {
            1: UserRole.PM,
            2: UserRole.ARCHITECT,
            3: UserRole.DEVELOPER,
            4: UserRole.QA,
            5: UserRole.DEVOPS,
            6: UserRole.DEVOPS,
            7: UserRole.SRE,
        }
        
        return phase_role_mapping.get(phase, UserRole.ADMIN)
    
    @staticmethod
    def can_review_phase(user: User, phase: int) -> bool:
        """
        Check if user can review a specific phase
        
        Args:
            user: User object
            phase: Phase number (1-7)
            
        Returns:
            True if user can review phase, False otherwise
        """
        # Admin can review all phases
        if UserRole.ADMIN in user.roles:
            return True
        
        # Get required role for phase
        required_role = PhasePermissionValidator.get_phase_reviewer_role(phase)
        
        # Check if user has required role
        return required_role in user.roles
    
    @staticmethod
    def get_reviewable_phases(user: User) -> List[int]:
        """
        Get list of phases user can review
        
        Args:
            user: User object
            
        Returns:
            List of phase numbers user can review
        """
        reviewable_phases = []
        
        # Admin can review all phases
        if UserRole.ADMIN in user.roles:
            return list(range(1, 8))
        
        # Check each phase
        for phase in range(1, 8):
            if PhasePermissionValidator.can_review_phase(user, phase):
                reviewable_phases.append(phase)
        
        return reviewable_phases
