"""
Tests for Prompt Template API routes.

Tests cover:
- Creating and retrieving prompt versions via API
- Variable injection via API
- Rollback and parameter updates
- Authorization checks
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from models import User
from auth import create_access_token


@pytest.fixture
def admin_user(db: Session) -> User:
    """Create an admin user for testing"""
    user = User(
        user_id="admin-user-123",
        email="admin@example.com",
        password_hash="hashed_password",
        roles=["Admin"],
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@pytest.fixture
def regular_user(db: Session) -> User:
    """Create a regular user for testing"""
    user = User(
        user_id="regular-user-456",
        email="user@example.com",
        password_hash="hashed_password",
        roles=["Developer"],
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@pytest.fixture
def admin_token(admin_user: User) -> str:
    """Generate admin user token"""
    token_response = create_access_token(
        admin_user.user_id,
        admin_user.email,
        admin_user.roles
    )
    return token_response.access_token


@pytest.fixture
def regular_token(regular_user: User) -> str:
    """Generate regular user token"""
    token_response = create_access_token(
        regular_user.user_id,
        regular_user.email,
        regular_user.roles
    )
    return token_response.access_token


class TestCreatePromptVersion:
    """Tests for POST /api/prompts/versions"""

    def test_create_prompt_version_admin_success(self, client: TestClient, admin_token: str):
        """Test creating prompt version as admin"""
        response = client.post(
            "/api/prompts/versions",
            json={
                "phase": 1,
                "template": "Generate requirements for {feature_name}",
                "parameters": {
                    "temperature": 0.3,
                    "max_tokens": 2000,
                    "top_p": 0.9,
                },
            },
            headers={"Authorization": f"Bearer {admin_token}"},
        )

        assert response.status_code == 201
        data = response.json()
        assert data["phase"] == 1
        assert data["version_number"] == 1
        assert data["template"] == "Generate requirements for {feature_name}"
        assert data["parameters"]["temperature"] == 0.3

    def test_create_prompt_version_non_admin_forbidden(self, client: TestClient, regular_token: str):
        """Test creating prompt version as non-admin"""
        response = client.post(
            "/api/prompts/versions",
            json={
                "phase": 1,
                "template": "test",
                "parameters": {
                    "temperature": 0.3,
                    "max_tokens": 2000,
                },
            },
            headers={"Authorization": f"Bearer {regular_token}"},
        )

        assert response.status_code == 403

    def test_create_prompt_version_invalid_phase(self, client: TestClient, admin_token: str):
        """Test creating prompt version with invalid phase"""
        response = client.post(
            "/api/prompts/versions",
            json={
                "phase": 8,
                "template": "test",
                "parameters": {
                    "temperature": 0.3,
                    "max_tokens": 2000,
                },
            },
            headers={"Authorization": f"Bearer {admin_token}"},
        )

        assert response.status_code == 422

    def test_create_prompt_version_invalid_temperature(self, client: TestClient, admin_token: str):
        """Test creating prompt version with invalid temperature"""
        response = client.post(
            "/api/prompts/versions",
            json={
                "phase": 1,
                "template": "test",
                "parameters": {
                    "temperature": 1.5,
                    "max_tokens": 2000,
                },
            },
            headers={"Authorization": f"Bearer {admin_token}"},
        )

        assert response.status_code == 422


class TestGetPromptVersions:
    """Tests for GET /api/prompts/versions/{phase}"""

    def test_get_prompt_versions_success(self, client: TestClient, admin_token: str, regular_token: str):
        """Test getting all prompt versions for a phase"""
        # Create two versions
        client.post(
            "/api/prompts/versions",
            json={
                "phase": 1,
                "template": "v1",
                "parameters": {
                    "temperature": 0.3,
                    "max_tokens": 2000,
                },
            },
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        client.post(
            "/api/prompts/versions",
            json={
                "phase": 1,
                "template": "v2",
                "parameters": {
                    "temperature": 0.4,
                    "max_tokens": 2500,
                },
            },
            headers={"Authorization": f"Bearer {admin_token}"},
        )

        # Get all versions
        response = client.get(
            "/api/prompts/versions/1",
            headers={"Authorization": f"Bearer {regular_token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["phase"] == 1
        assert data["total_count"] == 2
        assert len(data["versions"]) == 2
        # Should be ordered by version number descending
        assert data["versions"][0]["version_number"] == 2
        assert data["versions"][1]["version_number"] == 1

    def test_get_prompt_versions_empty(self, client: TestClient, regular_token: str):
        """Test getting prompt versions when none exist"""
        response = client.get(
            "/api/prompts/versions/1",
            headers={"Authorization": f"Bearer {regular_token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["total_count"] == 0
        assert len(data["versions"]) == 0


class TestGetLatestPromptVersion:
    """Tests for GET /api/prompts/versions/{phase}/latest"""

    def test_get_latest_prompt_version_success(self, client: TestClient, admin_token: str, regular_token: str):
        """Test getting latest prompt version"""
        # Create two versions
        client.post(
            "/api/prompts/versions",
            json={
                "phase": 1,
                "template": "v1",
                "parameters": {
                    "temperature": 0.3,
                    "max_tokens": 2000,
                },
            },
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        client.post(
            "/api/prompts/versions",
            json={
                "phase": 1,
                "template": "v2",
                "parameters": {
                    "temperature": 0.4,
                    "max_tokens": 2500,
                },
            },
            headers={"Authorization": f"Bearer {admin_token}"},
        )

        # Get latest
        response = client.get(
            "/api/prompts/versions/1/latest",
            headers={"Authorization": f"Bearer {regular_token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["version_number"] == 2
        assert data["template"] == "v2"

    def test_get_latest_prompt_version_not_found(self, client: TestClient, regular_token: str):
        """Test getting latest prompt version when none exist"""
        response = client.get(
            "/api/prompts/versions/1/latest",
            headers={"Authorization": f"Bearer {regular_token}"},
        )

        assert response.status_code == 404


class TestInjectVariables:
    """Tests for POST /api/prompts/inject-variables"""

    def test_inject_variables_success(self, client: TestClient, admin_token: str, regular_token: str):
        """Test injecting variables into template"""
        # Create a prompt version
        client.post(
            "/api/prompts/versions",
            json={
                "phase": 1,
                "template": "Feature: {feature_name}\nDescription: {feature_description}",
                "parameters": {
                    "temperature": 0.3,
                    "max_tokens": 2000,
                },
            },
            headers={"Authorization": f"Bearer {admin_token}"},
        )

        # Inject variables
        response = client.post(
            "/api/prompts/inject-variables",
            json={
                "phase": 1,
                "feature_name": "User Auth",
                "feature_description": "Implement user authentication",
            },
            headers={"Authorization": f"Bearer {regular_token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert "Feature: User Auth" in data["rendered_prompt"]
        assert "Description: Implement user authentication" in data["rendered_prompt"]
        assert data["phase"] == 1
        assert data["version_number"] == 1

    def test_inject_variables_with_artifacts(self, client: TestClient, admin_token: str, regular_token: str):
        """Test injecting variables with previous artifacts"""
        # Create a prompt version
        client.post(
            "/api/prompts/versions",
            json={
                "phase": 2,
                "template": "Feature: {feature_name}\n{previous_artifacts}",
                "parameters": {
                    "temperature": 0.4,
                    "max_tokens": 3000,
                },
            },
            headers={"Authorization": f"Bearer {admin_token}"},
        )

        # Inject variables with artifacts
        response = client.post(
            "/api/prompts/inject-variables",
            json={
                "phase": 2,
                "feature_name": "Architecture",
                "feature_description": "Design architecture",
                "previous_artifacts": "Previous requirements...",
            },
            headers={"Authorization": f"Bearer {regular_token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert "Feature: Architecture" in data["rendered_prompt"]
        assert "Previous requirements..." in data["rendered_prompt"]

    def test_inject_variables_missing_feature_name(self, client: TestClient, admin_token: str, regular_token: str):
        """Test injecting variables with missing feature name"""
        # Create a prompt version
        client.post(
            "/api/prompts/versions",
            json={
                "phase": 1,
                "template": "test",
                "parameters": {
                    "temperature": 0.3,
                    "max_tokens": 2000,
                },
            },
            headers={"Authorization": f"Bearer {admin_token}"},
        )

        # Try to inject without feature name
        response = client.post(
            "/api/prompts/inject-variables",
            json={
                "phase": 1,
                "feature_name": "",
                "feature_description": "test",
            },
            headers={"Authorization": f"Bearer {regular_token}"},
        )

        assert response.status_code == 422


class TestRollbackPrompt:
    """Tests for POST /api/prompts/rollback"""

    def test_rollback_prompt_success(self, client: TestClient, admin_token: str):
        """Test rolling back to previous prompt version"""
        # Create two versions
        client.post(
            "/api/prompts/versions",
            json={
                "phase": 1,
                "template": "v1",
                "parameters": {
                    "temperature": 0.3,
                    "max_tokens": 2000,
                },
            },
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        client.post(
            "/api/prompts/versions",
            json={
                "phase": 1,
                "template": "v2",
                "parameters": {
                    "temperature": 0.4,
                    "max_tokens": 2500,
                },
            },
            headers={"Authorization": f"Bearer {admin_token}"},
        )

        # Rollback to v1
        response = client.post(
            "/api/prompts/rollback",
            json={
                "phase": 1,
                "version_number": 1,
            },
            headers={"Authorization": f"Bearer {admin_token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["version_number"] == 3
        assert data["template"] == "v1"

    def test_rollback_prompt_non_admin_forbidden(self, client: TestClient, admin_token: str, regular_token: str):
        """Test rolling back as non-admin"""
        # Create a version
        client.post(
            "/api/prompts/versions",
            json={
                "phase": 1,
                "template": "v1",
                "parameters": {
                    "temperature": 0.3,
                    "max_tokens": 2000,
                },
            },
            headers={"Authorization": f"Bearer {admin_token}"},
        )

        # Try to rollback as non-admin
        response = client.post(
            "/api/prompts/rollback",
            json={
                "phase": 1,
                "version_number": 1,
            },
            headers={"Authorization": f"Bearer {regular_token}"},
        )

        assert response.status_code == 403


class TestUpdatePromptParameters:
    """Tests for PUT /api/prompts/parameters"""

    def test_update_prompt_parameters_success(self, client: TestClient, admin_token: str):
        """Test updating prompt parameters"""
        # Create a version
        client.post(
            "/api/prompts/versions",
            json={
                "phase": 1,
                "template": "test",
                "parameters": {
                    "temperature": 0.3,
                    "max_tokens": 2000,
                },
            },
            headers={"Authorization": f"Bearer {admin_token}"},
        )

        # Update parameters
        response = client.put(
            "/api/prompts/parameters",
            json={
                "phase": 1,
                "parameters": {
                    "temperature": 0.5,
                    "max_tokens": 3000,
                    "top_p": 0.95,
                },
            },
            headers={"Authorization": f"Bearer {admin_token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["version_number"] == 2
        assert data["parameters"]["temperature"] == 0.5
        assert data["parameters"]["max_tokens"] == 3000

    def test_update_prompt_parameters_non_admin_forbidden(self, client: TestClient, regular_token: str):
        """Test updating parameters as non-admin"""
        response = client.put(
            "/api/prompts/parameters",
            json={
                "phase": 1,
                "parameters": {
                    "temperature": 0.5,
                    "max_tokens": 3000,
                },
            },
            headers={"Authorization": f"Bearer {regular_token}"},
        )

        assert response.status_code == 403


class TestGetDefaultTemplate:
    """Tests for GET /api/prompts/default/{phase}"""

    def test_get_default_template_success(self, client: TestClient, regular_token: str):
        """Test getting default template"""
        response = client.get(
            "/api/prompts/default/1",
            headers={"Authorization": f"Bearer {regular_token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert "template" in data
        assert data["phase"] == 1
        assert len(data["template"]) > 0

    def test_get_default_template_all_phases(self, client: TestClient, regular_token: str):
        """Test getting default templates for all phases"""
        for phase in range(1, 8):
            response = client.get(
                f"/api/prompts/default/{phase}",
                headers={"Authorization": f"Bearer {regular_token}"},
            )

            assert response.status_code == 200
            data = response.json()
            assert data["phase"] == phase
            assert len(data["template"]) > 0

    def test_get_default_template_invalid_phase(self, client: TestClient, regular_token: str):
        """Test getting default template with invalid phase"""
        response = client.get(
            "/api/prompts/default/8",
            headers={"Authorization": f"Bearer {regular_token}"},
        )

        assert response.status_code == 422
