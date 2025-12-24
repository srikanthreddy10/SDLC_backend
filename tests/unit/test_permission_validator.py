"""
Tests for permission validator module
Tests permission validation for specific operations and resources
"""

import pytest
from datetime import datetime
from models import User, Feature
from rbac.validator import (
    PermissionValidator,
    PhasePermissionValidator,
)
from rbac.enforcement import UserRole
from error_handler import (
    AuthorizationError,
    ForbiddenError,
    NotFoundError,
    ErrorCode,
)


@pytest.fixture
def admin_user():
    """Create admin user for testing"""
    return User(
        user_id="admin-1",
        email="admin@example.com",
        roles=[UserRole.ADMIN],
        is_active=True,
        created_at=datetime.utcnow(),
    )


@pytest.fixture
def pm_user():
    """Create PM user for testing"""
    return User(
        user_id="pm-1",
        email="pm@example.com",
        roles=[UserRole.PM],
        is_active=True,
        created_at=datetime.utcnow(),
    )


@pytest.fixture
def architect_user():
    """Create Architect user for testing"""
    return User(
        user_id="arch-1",
        email="architect@example.com",
        roles=[UserRole.ARCHITECT],
        is_active=True,
        created_at=datetime.utcnow(),
    )


@pytest.fixture
def developer_user():
    """Create Developer user for testing"""
    return User(
        user_id="dev-1",
        email="developer@example.com",
        roles=[UserRole.DEVELOPER],
        is_active=True,
        created_at=datetime.utcnow(),
    )


@pytest.fixture
def feature(pm_user):
    """Create feature for testing"""
    return Feature(
        feature_id="feature-1",
        name="Test Feature",
        description="Test feature description",
        current_phase=1,
        status="initialized",
        owner_id=pm_user.user_id,
        created_at=datetime.utcnow(),
    )


class TestFeatureCreationPermission:
    """Test feature creation permission validation"""
    
    def test_admin_can_create_feature(self, admin_user):
        """Test admin can create features"""
        # Should not raise
        PermissionValidator.validate_feature_creation(admin_user)
    
    def test_pm_can_create_feature(self, pm_user):
        """Test PM can create features"""
        # Should not raise
        PermissionValidator.validate_feature_creation(pm_user)
    
    def test_developer_cannot_create_feature(self, developer_user):
        """Test developer cannot create features"""
        with pytest.raises(AuthorizationError) as exc_info:
            PermissionValidator.validate_feature_creation(developer_user)
        
        assert exc_info.value.error_code == ErrorCode.INSUFFICIENT_PERMISSIONS


class TestFeatureViewPermission:
    """Test feature view permission validation"""
    
    def test_admin_can_view_any_feature(self, admin_user, feature, db):
        """Test admin can view any feature"""
        # Should not raise
        PermissionValidator.validate_feature_view(admin_user, feature, db)
    
    def test_owner_can_view_own_feature(self, pm_user, feature, db):
        """Test owner can view their own feature"""
        # Should not raise
        PermissionValidator.validate_feature_view(pm_user, feature, db)
    
    def test_non_owner_can_view_feature_with_role(self, developer_user, feature, db):
        """Test non-owner can view feature if they have VIEW_FEATURE permission"""
        # Developer has VIEW_FEATURE permission, so should not raise
        PermissionValidator.validate_feature_view(developer_user, feature, db)
    
    def test_cannot_view_nonexistent_feature(self, admin_user, db):
        """Test cannot view nonexistent feature"""
        with pytest.raises(NotFoundError) as exc_info:
            PermissionValidator.validate_feature_view(admin_user, None, db)
        
        assert exc_info.value.error_code == ErrorCode.FEATURE_NOT_FOUND


class TestFeatureDeletionPermission:
    """Test feature deletion permission validation"""
    
    def test_admin_can_delete_any_feature(self, admin_user, feature):
        """Test admin can delete any feature"""
        # Should not raise
        PermissionValidator.validate_feature_deletion(admin_user, feature)
    
    def test_owner_cannot_delete_own_feature_without_permission(self, pm_user, feature):
        """Test owner cannot delete feature without DELETE_FEATURE permission"""
        # PM doesn't have DELETE_FEATURE permission
        with pytest.raises(AuthorizationError) as exc_info:
            PermissionValidator.validate_feature_deletion(pm_user, feature)
        
        assert exc_info.value.error_code == ErrorCode.INSUFFICIENT_PERMISSIONS
    
    def test_non_owner_cannot_delete_feature(self, developer_user, feature):
        """Test non-owner cannot delete feature"""
        # Developer doesn't have DELETE_FEATURE permission
        with pytest.raises(AuthorizationError) as exc_info:
            PermissionValidator.validate_feature_deletion(developer_user, feature)
        
        assert exc_info.value.error_code == ErrorCode.INSUFFICIENT_PERMISSIONS


class TestPhaseReviewPermission:
    """Test phase review permission validation"""
    
    def test_admin_can_review_any_phase(self, admin_user, feature):
        """Test admin can review any phase"""
        for phase in range(1, 8):
            # Should not raise
            PermissionValidator.validate_phase_review(admin_user, feature, phase)
    
    def test_pm_can_review_phase_1(self, pm_user, feature):
        """Test PM can review phase 1"""
        # Should not raise
        PermissionValidator.validate_phase_review(pm_user, feature, 1)
    
    def test_pm_cannot_review_phase_2(self, pm_user, feature):
        """Test PM cannot review phase 2"""
        with pytest.raises(AuthorizationError) as exc_info:
            PermissionValidator.validate_phase_review(pm_user, feature, 2)
        
        assert exc_info.value.error_code == ErrorCode.INSUFFICIENT_PERMISSIONS
    
    def test_architect_can_review_phase_2(self, architect_user, feature):
        """Test Architect can review phase 2"""
        # Should not raise
        PermissionValidator.validate_phase_review(architect_user, feature, 2)
    
    def test_developer_can_review_phase_3(self, developer_user, feature):
        """Test Developer can review phase 3"""
        # Should not raise
        PermissionValidator.validate_phase_review(developer_user, feature, 3)


class TestPhaseApprovalPermission:
    """Test phase approval permission validation"""
    
    def test_admin_can_approve_any_phase(self, admin_user, feature):
        """Test admin can approve any phase"""
        for phase in range(1, 8):
            # Should not raise
            PermissionValidator.validate_phase_approval(admin_user, feature, phase)
    
    def test_pm_can_approve_phase_1(self, pm_user, feature):
        """Test PM can approve phase 1"""
        # Should not raise
        PermissionValidator.validate_phase_approval(pm_user, feature, 1)
    
    def test_pm_cannot_approve_phase_2(self, pm_user, feature):
        """Test PM cannot approve phase 2"""
        with pytest.raises(AuthorizationError) as exc_info:
            PermissionValidator.validate_phase_approval(pm_user, feature, 2)
        
        assert exc_info.value.error_code == ErrorCode.INSUFFICIENT_PERMISSIONS


class TestRequestChangesPermission:
    """Test request changes permission validation"""
    
    def test_admin_can_request_changes_any_phase(self, admin_user, feature):
        """Test admin can request changes on any phase"""
        for phase in range(1, 8):
            # Should not raise
            PermissionValidator.validate_request_changes(admin_user, feature, phase)
    
    def test_pm_can_request_changes_phase_1(self, pm_user, feature):
        """Test PM can request changes on phase 1"""
        # Should not raise
        PermissionValidator.validate_request_changes(pm_user, feature, 1)
    
    def test_pm_cannot_request_changes_phase_2(self, pm_user, feature):
        """Test PM cannot request changes on phase 2"""
        with pytest.raises(AuthorizationError) as exc_info:
            PermissionValidator.validate_request_changes(pm_user, feature, 2)
        
        assert exc_info.value.error_code == ErrorCode.INSUFFICIENT_PERMISSIONS


class TestRegenerateArtifactPermission:
    """Test regenerate artifact permission validation"""
    
    def test_admin_can_regenerate_any_phase(self, admin_user, feature):
        """Test admin can regenerate any phase"""
        for phase in range(1, 8):
            # Should not raise
            PermissionValidator.validate_regenerate_artifact(admin_user, feature, phase)
    
    def test_pm_can_regenerate_phase_1(self, pm_user, feature):
        """Test PM can regenerate phase 1"""
        # Should not raise
        PermissionValidator.validate_regenerate_artifact(pm_user, feature, 1)
    
    def test_pm_cannot_regenerate_phase_2(self, pm_user, feature):
        """Test PM cannot regenerate phase 2"""
        with pytest.raises(AuthorizationError) as exc_info:
            PermissionValidator.validate_regenerate_artifact(pm_user, feature, 2)
        
        assert exc_info.value.error_code == ErrorCode.INSUFFICIENT_PERMISSIONS


class TestSettingsPermission:
    """Test settings permission validation"""
    
    def test_admin_can_view_settings(self, admin_user):
        """Test admin can view settings"""
        # Should not raise
        PermissionValidator.validate_settings_view(admin_user)
    
    def test_pm_cannot_view_settings(self, pm_user):
        """Test PM cannot view settings"""
        with pytest.raises(AuthorizationError) as exc_info:
            PermissionValidator.validate_settings_view(pm_user)
        
        assert exc_info.value.error_code == ErrorCode.INSUFFICIENT_PERMISSIONS
    
    def test_admin_can_update_settings(self, admin_user):
        """Test admin can update settings"""
        # Should not raise
        PermissionValidator.validate_settings_update(admin_user)
    
    def test_pm_cannot_update_settings(self, pm_user):
        """Test PM cannot update settings"""
        with pytest.raises(AuthorizationError) as exc_info:
            PermissionValidator.validate_settings_update(pm_user)
        
        assert exc_info.value.error_code == ErrorCode.INSUFFICIENT_PERMISSIONS


class TestUserManagementPermission:
    """Test user management permission validation"""
    
    def test_admin_can_manage_users(self, admin_user):
        """Test admin can manage users"""
        # Should not raise
        PermissionValidator.validate_user_management(admin_user)
    
    def test_pm_cannot_manage_users(self, pm_user):
        """Test PM cannot manage users"""
        with pytest.raises(AuthorizationError) as exc_info:
            PermissionValidator.validate_user_management(pm_user)
        
        assert exc_info.value.error_code == ErrorCode.INSUFFICIENT_PERMISSIONS


class TestRoleManagementPermission:
    """Test role management permission validation"""
    
    def test_admin_can_manage_roles(self, admin_user):
        """Test admin can manage roles"""
        # Should not raise
        PermissionValidator.validate_role_management(admin_user)
    
    def test_pm_cannot_manage_roles(self, pm_user):
        """Test PM cannot manage roles"""
        with pytest.raises(AuthorizationError) as exc_info:
            PermissionValidator.validate_role_management(pm_user)
        
        assert exc_info.value.error_code == ErrorCode.INSUFFICIENT_PERMISSIONS


class TestPhasePermissionValidator:
    """Test phase permission validator"""
    
    def test_get_phase_reviewer_role(self):
        """Test getting phase reviewer role"""
        assert PhasePermissionValidator.get_phase_reviewer_role(1) == UserRole.PM
        assert PhasePermissionValidator.get_phase_reviewer_role(2) == UserRole.ARCHITECT
        assert PhasePermissionValidator.get_phase_reviewer_role(3) == UserRole.DEVELOPER
        assert PhasePermissionValidator.get_phase_reviewer_role(4) == UserRole.QA
        assert PhasePermissionValidator.get_phase_reviewer_role(5) == UserRole.DEVOPS
        assert PhasePermissionValidator.get_phase_reviewer_role(6) == UserRole.DEVOPS
        assert PhasePermissionValidator.get_phase_reviewer_role(7) == UserRole.SRE
    
    def test_can_review_phase_admin(self, admin_user):
        """Test admin can review all phases"""
        for phase in range(1, 8):
            assert PhasePermissionValidator.can_review_phase(admin_user, phase)
    
    def test_can_review_phase_pm(self, pm_user):
        """Test PM can review phase 1"""
        assert PhasePermissionValidator.can_review_phase(pm_user, 1)
        assert not PhasePermissionValidator.can_review_phase(pm_user, 2)
    
    def test_get_reviewable_phases_admin(self, admin_user):
        """Test admin can review all phases"""
        phases = PhasePermissionValidator.get_reviewable_phases(admin_user)
        assert phases == list(range(1, 8))
    
    def test_get_reviewable_phases_pm(self, pm_user):
        """Test PM can review only phase 1"""
        phases = PhasePermissionValidator.get_reviewable_phases(pm_user)
        assert phases == [1]
    
    def test_get_reviewable_phases_architect(self, architect_user):
        """Test Architect can review only phase 2"""
        phases = PhasePermissionValidator.get_reviewable_phases(architect_user)
        assert phases == [2]
