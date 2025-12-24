"""
Tests for configuration loading and validation
"""

import os
import pytest
from pydantic import ValidationError
from config import (
    Settings,
    DatabaseSettings,
    LLMSettings,
    EmailSettings,
    JWTSettings,
    get_settings,
    validate_settings,
)


class TestDatabaseSettings:
    """Test database configuration"""

    def test_database_settings_defaults(self):
        """Test default database settings"""
        db = DatabaseSettings()
        assert db.user == "postgres"
        assert db.password == "postgres"
        assert db.db == "ai_feature_generator"
        assert db.pool_min == 5
        assert db.pool_max == 20

    def test_database_pool_validation(self):
        """Test database pool size validation"""
        # Valid pool sizes
        db = DatabaseSettings(pool_min=5, pool_max=20)
        assert db.pool_min == 5
        assert db.pool_max == 20

        # Invalid: pool_min < 1
        with pytest.raises(ValidationError):
            DatabaseSettings(pool_min=0)

        # Invalid: pool_max < pool_min
        with pytest.raises(ValidationError):
            DatabaseSettings(pool_min=10, pool_max=5)


class TestLLMSettings:
    """Test LLM configuration"""

    def test_llm_settings_defaults(self):
        """Test default LLM settings"""
        llm = LLMSettings()
        assert llm.provider == "openai"
        assert llm.context_window_min == 2000
        assert llm.context_window_max == 8000
        assert llm.context_window_default == 4000
        assert llm.max_retries == 3

    def test_llm_context_window_validation(self):
        """Test context window validation"""
        # Valid context window
        llm = LLMSettings(
            context_window_min=2000,
            context_window_max=8000,
            context_window_default=4000,
        )
        assert llm.context_window_default == 4000

        # Invalid: context_window_default < context_window_min
        with pytest.raises(ValidationError):
            LLMSettings(
                context_window_min=4000,
                context_window_max=8000,
                context_window_default=2000,
            )

        # Invalid: context_window_default > context_window_max
        with pytest.raises(ValidationError):
            LLMSettings(
                context_window_min=2000,
                context_window_max=4000,
                context_window_default=8000,
            )

        # Invalid: context_window < 1000
        with pytest.raises(ValidationError):
            LLMSettings(context_window_min=500)

        # Invalid: context_window > 10000
        with pytest.raises(ValidationError):
            LLMSettings(context_window_max=15000)

    def test_llm_max_retries_validation(self):
        """Test max retries validation"""
        # Valid retries
        llm = LLMSettings(max_retries=5)
        assert llm.max_retries == 5

        # Invalid: max_retries < 1
        with pytest.raises(ValidationError):
            LLMSettings(max_retries=0)

        # Invalid: max_retries > 10
        with pytest.raises(ValidationError):
            LLMSettings(max_retries=15)


class TestEmailSettings:
    """Test email configuration"""

    def test_email_settings_defaults(self):
        """Test default email settings"""
        email = EmailSettings()
        assert email.provider == "sendgrid"
        assert email.from_address == "noreply@example.com"

    def test_email_smtp_port_validation(self):
        """Test SMTP port validation"""
        # Valid port
        email = EmailSettings(smtp_port=587)
        assert email.smtp_port == 587

        # Invalid: port < 1
        with pytest.raises(ValidationError):
            EmailSettings(smtp_port=0)

        # Invalid: port > 65535
        with pytest.raises(ValidationError):
            EmailSettings(smtp_port=70000)


class TestJWTSettings:
    """Test JWT configuration"""

    def test_jwt_settings_defaults(self):
        """Test default JWT settings"""
        jwt = JWTSettings()
        assert jwt.algorithm == "HS256"
        assert jwt.expiration_hours == 24

    def test_jwt_expiration_validation(self):
        """Test JWT expiration validation"""
        # Valid expiration
        jwt = JWTSettings(expiration_hours=48)
        assert jwt.expiration_hours == 48

        # Invalid: expiration_hours < 1
        with pytest.raises(ValidationError):
            JWTSettings(expiration_hours=0)

        # Invalid: expiration_hours > 720 (30 days)
        with pytest.raises(ValidationError):
            JWTSettings(expiration_hours=1000)


class TestSettingsValidation:
    """Test overall settings validation"""

    def test_validate_settings_development(self):
        """Test settings validation in development mode"""
        os.environ["DEVELOPMENT_MODE"] = "True"
        result = validate_settings()
        # In development mode, some validations are relaxed
        assert isinstance(result, dict)
        assert "valid" in result
        assert "errors" in result
        assert "warnings" in result

    def test_validate_settings_production(self):
        """Test settings validation in production mode"""
        os.environ["DEVELOPMENT_MODE"] = "False"
        os.environ["JWT_SECRET_KEY"] = "dev-secret-key-change-in-production"
        result = validate_settings()
        # In production mode, JWT_SECRET_KEY must be changed
        assert not result["valid"]
        assert any("JWT_SECRET_KEY" in error for error in result["errors"])

    def test_get_settings_singleton(self):
        """Test that get_settings returns a singleton"""
        settings1 = get_settings()
        settings2 = get_settings()
        assert settings1 is settings2


class TestSettingsIntegration:
    """Integration tests for settings"""

    def test_settings_aggregation(self):
        """Test that all settings are properly aggregated"""
        settings = Settings()
        assert hasattr(settings, "database")
        assert hasattr(settings, "redis")
        assert hasattr(settings, "github")
        assert hasattr(settings, "llm")
        assert hasattr(settings, "chromadb")
        assert hasattr(settings, "pinecone")
        assert hasattr(settings, "email")
        assert hasattr(settings, "jwt")
        assert hasattr(settings, "n8n")
        assert hasattr(settings, "app")
        assert hasattr(settings, "feature")
        assert hasattr(settings, "security")
        assert hasattr(settings, "monitoring")

    def test_settings_validation_method(self):
        """Test the validate_required_settings method"""
        settings = Settings()
        result = settings.validate_required_settings()
        assert isinstance(result, dict)
        assert "valid" in result
        assert "errors" in result
        assert "warnings" in result


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
