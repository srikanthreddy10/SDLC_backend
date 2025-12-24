"""
Tests for RBAC enforcement module
Tests role-based access control, permissions, and GitHub Teams mapping
"""

import pytest
from datetime import datetime
from models import User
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
)


@pytest.fixture
def admin_user():
    """Create admin user for testing"""
    user = User(
        user_id="admin-1",
        email="admin@example.com",
        roles=[UserRole.ADMIN],
        is_active=True,
        created_at=datetime.utcnow(),
    )
    return user


@pytest.fixture
def pm_user():
    """Create PM user for testing"""
    user = User(
        user_id="pm-1",
        email="pm@example.com",
        roles=[UserRole.PM],
        is_active=True,
        created_at=datetime.utcnow(),
    )
    return user


@pytest.fixture
def architect_user():
    """Create Architect user for testing"""
    user = User(
        user_id="arch-1",
        email="architect@example.com",
        roles=[UserRole.ARCHITECT],
        is_active=True,
        created_at=datetime.utcnow(),
    )
    return user


@pytest.fixture
def developer_user():
    """Create Developer user for testing"""
    user = User(
        user_id="dev-1",
        email="developer@example.com",
        roles=[UserRole.DEVELOPER],
        is_active=True,
        created_at=datetime.utcnow(),
    )
    return user


@pytest.fixture
def multi_role_user():
    """Create user with multiple roles"""
    user = User(
        user_id="multi-1",
        email="multi@example.com",
        roles=[UserRole.ARCHITECT, UserRole.DEVELOPER],
        is_active=True,
        created_at=datetime.utcnow(),
    )
    return user


class TestRolePermissions:
    """Test role to permission mappings"""
    
    def test_admin_has_all_permissions(self, admin_user):
        """Test admin has all permissions"""
        for permission in [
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
        ]:
            assert has_permission(admin_user, permission)
    
    def test_pm_has_feature_creation_permission(self, pm_user):
        """Test PM can create features"""
        assert has_permission(pm_user, Permission.CREATE_FEATURE)
    
    def test_pm_cannot_manage_users(self, pm_user):
        """Test PM cannot manage users"""
        assert not has_permission(pm_user, Permission.MANAGE_USERS)
    
    def test_developer_can_review_phase(self, developer_user):
        """Test Developer can review phases"""
        assert has_permission(developer_user, Permission.REVIEW_PHASE)
    
    def test_developer_cannot_create_feature(self, developer_user):
        """Test Developer cannot create features"""
        assert not has_permission(developer_user, Permission.CREATE_FEATURE)


class TestRoleChecking:
    """Test role checking functions"""
    
    def test_has_role_admin(self, admin_user):
        """Test has_role for admin"""
        assert has_role(admin_user, UserRole.ADMIN)
    
    def test_has_role_pm(self, pm_user):
        """Test has_role for PM"""
        assert has_role(pm_user, UserRole.PM)
    
    def test_has_role_negative(self, pm_user):
        """Test has_role returns False for non-existent role"""
        assert not has_role(pm_user, UserRole.ARCHITECT)
    
    def test_admin_has_any_role(self, admin_user):
        """Test admin has any role"""
        assert has_any_role(admin_user, [UserRole.PM, UserRole.ARCHITECT])
    
    def test_has_any_role_positive(self, multi_role_user):
        """Test has_any_role with matching role"""
        assert has_any_role(multi_role_user, [UserRole.ARCHITECT, UserRole.QA])
    
    def test_has_any_role_negative(self, pm_user):
        """Test has_any_role with no matching roles"""
        assert not has_any_role(pm_user, [UserRole.ARCHITECT, UserRole.DEVELOPER])
    
    def test_has_all_roles_positive(self, multi_role_user):
        """Test has_all_roles with all matching roles"""
        assert has_all_roles(multi_role_user, [UserRole.ARCHITECT, UserRole.DEVELOPER])
    
    def test_has_all_roles_partial(self, multi_role_user):
        """Test has_all_roles with partial matching roles"""
        assert not has_all_roles(multi_role_user, [UserRole.ARCHITECT, UserRole.QA])
    
    def test_admin_has_all_roles(self, admin_user):
        """Test admin has all roles"""
        assert has_all_roles(admin_user, [UserRole.PM, UserRole.ARCHITECT, UserRole.DEVELOPER])


class TestPhaseAccess:
    """Test phase access validation"""
    
    def test_admin_can_access_all_phases(self, admin_user):
        """Test admin can access all phases"""
        for phase in range(1, 8):
            assert validate_phase_access(admin_user, phase)
    
    def test_pm_can_access_phase_1(self, pm_user):
        """Test PM can access phase 1 (Requirements)"""
        assert validate_phase_access(pm_user, 1)
    
    def test_pm_cannot_access_phase_2(self, pm_user):
        """Test PM cannot access phase 2 (Architecture)"""
        assert not validate_phase_access(pm_user, 2)
    
    def test_architect_can_access_phase_2(self, architect_user):
        """Test Architect can access phase 2 (Architecture)"""
        assert validate_phase_access(architect_user, 2)
    
    def test_developer_can_access_phase_3(self, developer_user):
        """Test Developer can access phase 3 (Implementation)"""
        assert validate_phase_access(developer_user, 3)


class TestFeatureAccess:
    """Test feature access validation"""
    
    def test_admin_can_access_any_feature(self, admin_user):
        """Test admin can access any feature"""
        assert validate_feature_access(admin_user, "other-owner-id")
    
    def test_owner_can_access_own_feature(self, pm_user):
        """Test owner can access their own feature"""
        assert validate_feature_access(pm_user, pm_user.user_id, require_owner=False)
    
    def test_non_owner_cannot_access_feature_with_owner_check(self, pm_user):
        """Test non-owner cannot access feature with owner check"""
        assert not validate_feature_access(pm_user, "other-owner-id", require_owner=True)
    
    def test_owner_can_access_feature_with_owner_check(self, pm_user):
        """Test owner can access feature with owner check"""
        assert validate_feature_access(pm_user, pm_user.user_id, require_owner=True)


class TestGitHubTeamsMapping:
    """Test GitHub Teams to roles mapping"""
    
    def test_map_admin_team(self):
        """Test mapping admin team"""
        teams = ["admins"]
        roles = GitHubTeamsRoleMapper.map_github_teams_to_roles(teams)
        assert UserRole.ADMIN in roles
    
    def test_map_pm_team(self):
        """Test mapping PM team"""
        teams = ["product-managers"]
        roles = GitHubTeamsRoleMapper.map_github_teams_to_roles(teams)
        assert UserRole.PM in roles
    
    def test_map_multiple_teams(self):
        """Test mapping multiple teams"""
        teams = ["architects", "developers"]
        roles = GitHubTeamsRoleMapper.map_github_teams_to_roles(teams)
        assert UserRole.ARCHITECT in roles
        assert UserRole.DEVELOPER in roles
    
    def test_map_unknown_team(self):
        """Test mapping unknown team"""
        teams = ["unknown-team"]
        roles = GitHubTeamsRoleMapper.map_github_teams_to_roles(teams)
        assert len(roles) == 0
    
    def test_map_mixed_teams(self):
        """Test mapping mix of known and unknown teams"""
        teams = ["architects", "unknown-team", "qa-engineers"]
        roles = GitHubTeamsRoleMapper.map_github_teams_to_roles(teams)
        assert UserRole.ARCHITECT in roles
        assert UserRole.QA in roles
        assert len(roles) == 2
    
    def test_map_case_insensitive(self):
        """Test mapping is case insensitive"""
        teams = ["Admins", "PRODUCT-MANAGERS"]
        roles = GitHubTeamsRoleMapper.map_github_teams_to_roles(teams)
        assert UserRole.ADMIN in roles
        assert UserRole.PM in roles
    
    def test_no_duplicate_roles(self):
        """Test no duplicate roles in mapping"""
        teams = ["admins", "admins", "product-managers"]
        roles = GitHubTeamsRoleMapper.map_github_teams_to_roles(teams)
        assert roles.count(UserRole.ADMIN) == 1


class TestRolePermissionMapping:
    """Test role to permission mapping"""
    
    def test_all_roles_have_permissions(self):
        """Test all roles have permissions defined"""
        for role in UserRole.ALL_ROLES:
            assert role in ROLE_PERMISSIONS
            assert len(ROLE_PERMISSIONS[role]) > 0
    
    def test_admin_has_most_permissions(self):
        """Test admin has most permissions"""
        admin_perms = len(ROLE_PERMISSIONS[UserRole.ADMIN])
        for role in UserRole.ALL_ROLES:
            if role != UserRole.ADMIN:
                assert len(ROLE_PERMISSIONS[role]) <= admin_perms
    
    def test_all_permissions_assigned(self):
        """Test all permissions are assigned to at least one role"""
        all_permissions = set()
        for perms in ROLE_PERMISSIONS.values():
            all_permissions.update(perms)
        
        # Check that all Permission constants are used
        expected_permissions = {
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
        }
        
        assert expected_permissions.issubset(all_permissions)
