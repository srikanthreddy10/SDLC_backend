"""
Tests for Settings API routes
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from datetime import datetime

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


class TestGetSettings:
    """Tests for GET /api/settings endpoint"""
    
    def test_get_settings_admin_success(self, client: TestClient, admin_token: str):
        """Test getting settings as admin user"""
        response = client.get(
            "/api/settings",
            headers={"Authorization": f"Bearer {admin_token}"}
        )
        
        assert response.status_code == 200
        data = response.json()
        
        # Verify response structure
        assert "github" in data
        assert "llm" in data
        assert "email" in data
        assert "feature" in data
        assert "prompt_parameters" in data
        assert "updated_at" in data
        
        # Verify LLM settings
        assert "provider" in data["llm"]
        assert "context_window_default" in data["llm"]
        
        # Verify feature settings
        assert "rate_limit_features_per_minute" in data["feature"]
        assert "phase_transition_timeout" in data["feature"]
        
        # Verify prompt parameters for all 7 phases
        assert len(data["prompt_parameters"]) == 7
        for phase in range(1, 8):
            assert str(phase) in data["prompt_parameters"]
            assert "temperature" in data["prompt_parameters"][str(phase)]
            assert "max_tokens" in data["prompt_parameters"][str(phase)]
    
    def test_get_settings_non_admin_forbidden(self, client: TestClient, regular_token: str):
        """Test getting settings as non-admin user returns 403"""
        response = client.get(
            "/api/settings",
            headers={"Authorization": f"Bearer {regular_token}"}
        )
        
        assert response.status_code == 403
        data = response.json()
        assert data["error_code"] == "INSUFFICIENT_PERMISSIONS"
    
    def test_get_settings_no_auth_unauthorized(self, client: TestClient):
        """Test getting settings without authentication returns 401"""
        response = client.get("/api/settings")
        
        assert response.status_code == 401
        data = response.json()
        assert data["error_code"] == "UNAUTHORIZED"


class TestUpdateSettings:
    """Tests for PUT /api/settings endpoint"""
    
    def test_update_llm_settings_admin_success(self, client: TestClient, admin_token: str):
        """Test updating LLM settings as admin"""
        update_data = {
            "llm": {
                "provider": "openai",
                "openai_api_key": "sk-test-key",
                "openai_model": "gpt-4",
                "context_window_default": 4000,
            }
        }
        
        response = client.put(
            "/api/settings",
            json=update_data,
            headers={"Authorization": f"Bearer {admin_token}"}
        )
        
        assert response.status_code == 200
        data = response.json()
        
        # Verify response structure
        assert "llm" in data
        assert data["llm"]["provider"] == "openai"
        assert data["llm"]["openai_model"] == "gpt-4"
        assert data["llm"]["context_window_default"] == 4000
    
    def test_update_feature_settings_admin_success(self, client: TestClient, admin_token: str):
        """Test updating feature settings as admin"""
        update_data = {
            "feature": {
                "rate_limit_features_per_minute": 10,
                "phase_transition_timeout": 120,
                "soft_delete_retention_days": 60,
                "log_retention_days": 90,
            }
        }
        
        response = client.put(
            "/api/settings",
            json=update_data,
            headers={"Authorization": f"Bearer {admin_token}"}
        )
        
        assert response.status_code == 200
        data = response.json()
        
        # Verify response structure
        assert "feature" in data
        assert data["feature"]["rate_limit_features_per_minute"] == 10
        assert data["feature"]["phase_transition_timeout"] == 120
    
    def test_update_settings_non_admin_forbidden(self, client: TestClient, regular_token: str):
        """Test updating settings as non-admin user returns 403"""
        update_data = {
            "feature": {
                "rate_limit_features_per_minute": 10,
            }
        }
        
        response = client.put(
            "/api/settings",
            json=update_data,
            headers={"Authorization": f"Bearer {regular_token}"}
        )
        
        assert response.status_code == 403
        data = response.json()
        assert data["error_code"] == "INSUFFICIENT_PERMISSIONS"
    
    def test_update_settings_no_auth_unauthorized(self, client: TestClient):
        """Test updating settings without authentication returns 401"""
        update_data = {
            "feature": {
                "rate_limit_features_per_minute": 10,
            }
        }
        
        response = client.put(
            "/api/settings",
            json=update_data,
        )
        
        assert response.status_code == 401
        data = response.json()
        assert data["error_code"] == "UNAUTHORIZED"
    
    def test_update_llm_settings_invalid_provider(self, client: TestClient, admin_token: str):
        """Test updating LLM settings with invalid provider"""
        update_data = {
            "llm": {
                "provider": "invalid_provider",
                "openai_api_key": "sk-test-key",
                "openai_model": "gpt-4",
            }
        }
        
        response = client.put(
            "/api/settings",
            json=update_data,
            headers={"Authorization": f"Bearer {admin_token}"}
        )
        
        assert response.status_code == 422  # Validation error
    
    def test_update_feature_settings_invalid_rate_limit(self, client: TestClient, admin_token: str):
        """Test updating feature settings with invalid rate limit"""
        update_data = {
            "feature": {
                "rate_limit_features_per_minute": 0,  # Invalid: must be >= 1
            }
        }
        
        response = client.put(
            "/api/settings",
            json=update_data,
            headers={"Authorization": f"Bearer {admin_token}"}
        )
        
        assert response.status_code == 422  # Validation error


class TestValidateSettings:
    """Tests for POST /api/settings/validate endpoint"""
    
    def test_validate_valid_llm_settings(self, client: TestClient, admin_token: str):
        """Test validating valid LLM settings"""
        validate_data = {
            "llm": {
                "provider": "openai",
                "openai_api_key": "sk-test-key",
                "openai_model": "gpt-4",
            }
        }
        
        response = client.post(
            "/api/settings/validate",
            json=validate_data,
            headers={"Authorization": f"Bearer {admin_token}"}
        )
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["valid"] is True
        assert len(data["errors"]) == 0
    
    def test_validate_invalid_llm_settings_missing_key(self, client: TestClient, admin_token: str):
        """Test validating invalid LLM settings with missing API key"""
        validate_data = {
            "llm": {
                "provider": "openai",
                "openai_model": "gpt-4",
                # Missing openai_api_key
            }
        }
        
        response = client.post(
            "/api/settings/validate",
            json=validate_data,
            headers={"Authorization": f"Bearer {admin_token}"}
        )
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["valid"] is False
        assert len(data["errors"]) > 0
        assert any("OpenAI API key" in error for error in data["errors"])
    
    def test_validate_invalid_email_settings(self, client: TestClient, admin_token: str):
        """Test validating invalid email settings"""
        validate_data = {
            "email": {
                "provider": "sendgrid",
                # Missing sendgrid_api_key
                "from_address": "test@example.com",
            }
        }
        
        response = client.post(
            "/api/settings/validate",
            json=validate_data,
            headers={"Authorization": f"Bearer {admin_token}"}
        )
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["valid"] is False
        assert len(data["errors"]) > 0
        assert any("SendGrid API key" in error for error in data["errors"])
    
    def test_validate_settings_non_admin_forbidden(self, client: TestClient, regular_token: str):
        """Test validating settings as non-admin user returns 403"""
        validate_data = {
            "llm": {
                "provider": "openai",
                "openai_api_key": "sk-test-key",
                "openai_model": "gpt-4",
            }
        }
        
        response = client.post(
            "/api/settings/validate",
            json=validate_data,
            headers={"Authorization": f"Bearer {regular_token}"}
        )
        
        assert response.status_code == 403
        data = response.json()
        assert data["error_code"] == "INSUFFICIENT_PERMISSIONS"
    
    def test_validate_settings_no_auth_unauthorized(self, client: TestClient):
        """Test validating settings without authentication returns 401"""
        validate_data = {
            "llm": {
                "provider": "openai",
                "openai_api_key": "sk-test-key",
                "openai_model": "gpt-4",
            }
        }
        
        response = client.post(
            "/api/settings/validate",
            json=validate_data,
        )
        
        assert response.status_code == 401
        data = response.json()
        assert data["error_code"] == "UNAUTHORIZED"
    
    def test_validate_multiple_settings(self, client: TestClient, admin_token: str):
        """Test validating multiple settings at once"""
        validate_data = {
            "llm": {
                "provider": "anthropic",
                "anthropic_api_key": "sk-ant-test-key",
                "anthropic_model": "claude-3-opus",
            },
            "email": {
                "provider": "smtp",
                "from_address": "noreply@example.com",
                "smtp_host": "smtp.example.com",
                "smtp_port": 587,
                "smtp_username": "user",
                "smtp_password": "pass",
            },
            "feature": {
                "rate_limit_features_per_minute": 5,
                "phase_transition_timeout": 60,
                "soft_delete_retention_days": 90,
                "log_retention_days": 180,
            }
        }
        
        response = client.post(
            "/api/settings/validate",
            json=validate_data,
            headers={"Authorization": f"Bearer {admin_token}"}
        )
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["valid"] is True
        assert len(data["errors"]) == 0
