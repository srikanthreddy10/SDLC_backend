"""
Tests for Prompt Template Service.

Tests cover:
- Creating and retrieving prompt versions
- Variable injection into templates
- Prompt versioning and rollback
- Parameter validation
"""

import pytest
from sqlalchemy.orm import Session
from datetime import datetime

from models import User, PromptVersion
from prompt_template_service import PromptTemplateService
from error_handler import NotFoundError, ValidationError


@pytest.fixture
def test_user(db: Session) -> User:
    """Create a test user"""
    user = User(
        user_id="test-user-123",
        email="test@example.com",
        password_hash="hashed_password",
        roles=["Admin"],
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@pytest.fixture
def service(db: Session) -> PromptTemplateService:
    """Create a PromptTemplateService instance"""
    return PromptTemplateService(db)


class TestCreatePromptVersion:
    """Tests for creating prompt versions"""

    def test_create_prompt_version_success(self, service: PromptTemplateService, test_user: User):
        """Test creating a prompt version successfully"""
        template = "Generate requirements for {feature_name}: {feature_description}"
        parameters = {"temperature": 0.3, "max_tokens": 2000, "top_p": 0.9}

        prompt_version = service.create_prompt_version(
            phase=1,
            template=template,
            parameters=parameters,
            created_by_user_id=test_user.user_id,
        )

        assert prompt_version.prompt_id is not None
        assert prompt_version.phase == 1
        assert prompt_version.template == template
        assert prompt_version.parameters == parameters
        assert prompt_version.version_number == 1
        assert prompt_version.created_by == test_user.user_id

    def test_create_prompt_version_invalid_phase(self, service: PromptTemplateService, test_user: User):
        """Test creating prompt version with invalid phase"""
        with pytest.raises(ValidationError):
            service.create_prompt_version(
                phase=8,
                template="test",
                parameters={"temperature": 0.3, "max_tokens": 2000},
                created_by_user_id=test_user.user_id,
            )

    def test_create_prompt_version_empty_template(self, service: PromptTemplateService, test_user: User):
        """Test creating prompt version with empty template"""
        with pytest.raises(ValidationError):
            service.create_prompt_version(
                phase=1,
                template="",
                parameters={"temperature": 0.3, "max_tokens": 2000},
                created_by_user_id=test_user.user_id,
            )

    def test_create_prompt_version_invalid_temperature(self, service: PromptTemplateService, test_user: User):
        """Test creating prompt version with invalid temperature"""
        with pytest.raises(ValidationError):
            service.create_prompt_version(
                phase=1,
                template="test",
                parameters={"temperature": 1.5, "max_tokens": 2000},
                created_by_user_id=test_user.user_id,
            )

    def test_create_prompt_version_invalid_max_tokens(self, service: PromptTemplateService, test_user: User):
        """Test creating prompt version with invalid max_tokens"""
        with pytest.raises(ValidationError):
            service.create_prompt_version(
                phase=1,
                template="test",
                parameters={"temperature": 0.3, "max_tokens": 500},
                created_by_user_id=test_user.user_id,
            )

    def test_create_prompt_version_increments_version_number(
        self, service: PromptTemplateService, test_user: User
    ):
        """Test that version numbers increment correctly"""
        template = "test template"
        parameters = {"temperature": 0.3, "max_tokens": 2000}

        v1 = service.create_prompt_version(
            phase=1,
            template=template,
            parameters=parameters,
            created_by_user_id=test_user.user_id,
        )
        assert v1.version_number == 1

        v2 = service.create_prompt_version(
            phase=1,
            template=template + " v2",
            parameters=parameters,
            created_by_user_id=test_user.user_id,
        )
        assert v2.version_number == 2

    def test_create_prompt_version_with_quality_score(
        self, service: PromptTemplateService, test_user: User
    ):
        """Test creating prompt version with quality score"""
        prompt_version = service.create_prompt_version(
            phase=1,
            template="test",
            parameters={"temperature": 0.3, "max_tokens": 2000},
            created_by_user_id=test_user.user_id,
            quality_score=0.95,
        )

        assert prompt_version.quality_score == 0.95


class TestGetPromptVersion:
    """Tests for retrieving prompt versions"""

    def test_get_latest_prompt_version(self, service: PromptTemplateService, test_user: User):
        """Test getting the latest prompt version"""
        service.create_prompt_version(
            phase=1,
            template="v1",
            parameters={"temperature": 0.3, "max_tokens": 2000},
            created_by_user_id=test_user.user_id,
        )
        service.create_prompt_version(
            phase=1,
            template="v2",
            parameters={"temperature": 0.4, "max_tokens": 2500},
            created_by_user_id=test_user.user_id,
        )

        latest = service.get_prompt_version(phase=1)
        assert latest.version_number == 2
        assert latest.template == "v2"

    def test_get_specific_prompt_version(self, service: PromptTemplateService, test_user: User):
        """Test getting a specific prompt version"""
        service.create_prompt_version(
            phase=1,
            template="v1",
            parameters={"temperature": 0.3, "max_tokens": 2000},
            created_by_user_id=test_user.user_id,
        )
        service.create_prompt_version(
            phase=1,
            template="v2",
            parameters={"temperature": 0.4, "max_tokens": 2500},
            created_by_user_id=test_user.user_id,
        )

        v1 = service.get_prompt_version(phase=1, version_number=1)
        assert v1.version_number == 1
        assert v1.template == "v1"

    def test_get_prompt_version_not_found(self, service: PromptTemplateService):
        """Test getting non-existent prompt version"""
        with pytest.raises(NotFoundError):
            service.get_prompt_version(phase=1)

    def test_get_prompt_version_invalid_phase(self, service: PromptTemplateService):
        """Test getting prompt version with invalid phase"""
        with pytest.raises(ValidationError):
            service.get_prompt_version(phase=8)


class TestGetAllPromptVersions:
    """Tests for retrieving all prompt versions"""

    def test_get_all_prompt_versions(self, service: PromptTemplateService, test_user: User):
        """Test getting all versions for a phase"""
        service.create_prompt_version(
            phase=1,
            template="v1",
            parameters={"temperature": 0.3, "max_tokens": 2000},
            created_by_user_id=test_user.user_id,
        )
        service.create_prompt_version(
            phase=1,
            template="v2",
            parameters={"temperature": 0.4, "max_tokens": 2500},
            created_by_user_id=test_user.user_id,
        )

        versions = service.get_all_prompt_versions(phase=1)
        assert len(versions) == 2
        # Should be ordered by version number descending
        assert versions[0].version_number == 2
        assert versions[1].version_number == 1

    def test_get_all_prompt_versions_empty(self, service: PromptTemplateService):
        """Test getting all versions when none exist"""
        versions = service.get_all_prompt_versions(phase=1)
        assert len(versions) == 0

    def test_get_all_prompt_versions_invalid_phase(self, service: PromptTemplateService):
        """Test getting all versions with invalid phase"""
        with pytest.raises(ValidationError):
            service.get_all_prompt_versions(phase=8)


class TestInjectVariables:
    """Tests for variable injection"""

    def test_inject_variables_success(self, service: PromptTemplateService):
        """Test injecting variables into template"""
        template = "Feature: {feature_name}\nDescription: {feature_description}"

        rendered = service.inject_variables(
            template=template,
            feature_name="User Auth",
            feature_description="Implement user authentication",
        )

        assert "Feature: User Auth" in rendered
        assert "Description: Implement user authentication" in rendered

    def test_inject_variables_with_artifacts(self, service: PromptTemplateService):
        """Test injecting variables with previous artifacts"""
        template = "Feature: {feature_name}\n{previous_artifacts}"

        rendered = service.inject_variables(
            template=template,
            feature_name="User Auth",
            feature_description="Implement user authentication",
            previous_artifacts="Previous requirements...",
        )

        assert "Feature: User Auth" in rendered
        assert "Previous requirements..." in rendered

    def test_inject_variables_with_feedback(self, service: PromptTemplateService):
        """Test injecting variables with feedback"""
        template = "Feature: {feature_name}\n{feedback}"

        rendered = service.inject_variables(
            template=template,
            feature_name="User Auth",
            feature_description="Implement user authentication",
            feedback="Add OAuth support",
        )

        assert "Feature: User Auth" in rendered
        assert "Add OAuth support" in rendered

    def test_inject_variables_empty_template(self, service: PromptTemplateService):
        """Test injecting variables with empty template"""
        with pytest.raises(ValidationError):
            service.inject_variables(
                template="",
                feature_name="Test",
                feature_description="Test description",
            )

    def test_inject_variables_missing_feature_name(self, service: PromptTemplateService):
        """Test injecting variables with missing feature name"""
        with pytest.raises(ValidationError):
            service.inject_variables(
                template="test",
                feature_name="",
                feature_description="Test description",
            )

    def test_inject_variables_missing_feature_description(self, service: PromptTemplateService):
        """Test injecting variables with missing feature description"""
        with pytest.raises(ValidationError):
            service.inject_variables(
                template="test",
                feature_name="Test",
                feature_description="",
            )


class TestGetDefaultTemplate:
    """Tests for getting default templates"""

    def test_get_default_template_all_phases(self, service: PromptTemplateService):
        """Test getting default templates for all phases"""
        for phase in range(1, 8):
            template = service.get_default_template(phase)
            assert template is not None
            assert len(template) > 0
            assert "{feature_name}" in template
            assert "{feature_description}" in template

    def test_get_default_template_invalid_phase(self, service: PromptTemplateService):
        """Test getting default template with invalid phase"""
        with pytest.raises(ValidationError):
            service.get_default_template(phase=8)


class TestInitializeDefaultTemplates:
    """Tests for initializing default templates"""

    def test_initialize_default_templates(self, service: PromptTemplateService, test_user: User):
        """Test initializing all default templates"""
        service.initialize_default_templates(test_user.user_id)

        # Verify all phases have version 1
        for phase in range(1, 8):
            version = service.get_prompt_version(phase, version_number=1)
            assert version is not None
            assert version.phase == phase
            assert version.version_number == 1

    def test_initialize_default_templates_invalid_user(self, service: PromptTemplateService):
        """Test initializing with invalid user"""
        with pytest.raises(ValidationError):
            service.initialize_default_templates("invalid-user-id")


class TestUpdatePromptParameters:
    """Tests for updating prompt parameters"""

    def test_update_prompt_parameters(self, service: PromptTemplateService, test_user: User):
        """Test updating prompt parameters"""
        service.create_prompt_version(
            phase=1,
            template="test",
            parameters={"temperature": 0.3, "max_tokens": 2000},
            created_by_user_id=test_user.user_id,
        )

        new_params = {"temperature": 0.5, "max_tokens": 3000, "top_p": 0.95}
        updated = service.update_prompt_parameters(
            phase=1,
            parameters=new_params,
            created_by_user_id=test_user.user_id,
        )

        assert updated.version_number == 2
        assert updated.parameters == new_params
        assert updated.template == "test"  # Template should be same

    def test_update_prompt_parameters_invalid_temperature(
        self, service: PromptTemplateService, test_user: User
    ):
        """Test updating with invalid temperature"""
        service.create_prompt_version(
            phase=1,
            template="test",
            parameters={"temperature": 0.3, "max_tokens": 2000},
            created_by_user_id=test_user.user_id,
        )

        with pytest.raises(ValidationError):
            service.update_prompt_parameters(
                phase=1,
                parameters={"temperature": 1.5, "max_tokens": 2000},
                created_by_user_id=test_user.user_id,
            )


class TestRollbackToVersion:
    """Tests for rolling back to previous versions"""

    def test_rollback_to_version(self, service: PromptTemplateService, test_user: User):
        """Test rolling back to a previous version"""
        v1 = service.create_prompt_version(
            phase=1,
            template="v1",
            parameters={"temperature": 0.3, "max_tokens": 2000},
            created_by_user_id=test_user.user_id,
        )
        service.create_prompt_version(
            phase=1,
            template="v2",
            parameters={"temperature": 0.4, "max_tokens": 2500},
            created_by_user_id=test_user.user_id,
        )

        rollback = service.rollback_to_version(
            phase=1,
            version_number=1,
            created_by_user_id=test_user.user_id,
        )

        assert rollback.version_number == 3
        assert rollback.template == v1.template
        assert rollback.parameters == v1.parameters

    def test_rollback_to_version_not_found(self, service: PromptTemplateService, test_user: User):
        """Test rolling back to non-existent version"""
        with pytest.raises(NotFoundError):
            service.rollback_to_version(
                phase=1,
                version_number=1,
                created_by_user_id=test_user.user_id,
            )


class TestValidateParameters:
    """Tests for parameter validation"""

    def test_validate_parameters_valid(self, service: PromptTemplateService):
        """Test validating valid parameters"""
        params = {"temperature": 0.5, "max_tokens": 2500, "top_p": 0.9}
        # Should not raise
        service._validate_parameters(params)

    def test_validate_parameters_invalid_type(self, service: PromptTemplateService):
        """Test validating parameters with invalid type"""
        with pytest.raises(ValidationError):
            service._validate_parameters("not a dict")

    def test_validate_parameters_temperature_too_high(self, service: PromptTemplateService):
        """Test validating temperature too high"""
        with pytest.raises(ValidationError):
            service._validate_parameters({"temperature": 1.5})

    def test_validate_parameters_temperature_too_low(self, service: PromptTemplateService):
        """Test validating temperature too low"""
        with pytest.raises(ValidationError):
            service._validate_parameters({"temperature": -0.1})

    def test_validate_parameters_max_tokens_too_low(self, service: PromptTemplateService):
        """Test validating max_tokens too low"""
        with pytest.raises(ValidationError):
            service._validate_parameters({"max_tokens": 500})

    def test_validate_parameters_max_tokens_too_high(self, service: PromptTemplateService):
        """Test validating max_tokens too high"""
        with pytest.raises(ValidationError):
            service._validate_parameters({"max_tokens": 10000})

    def test_validate_parameters_top_p_too_high(self, service: PromptTemplateService):
        """Test validating top_p too high"""
        with pytest.raises(ValidationError):
            service._validate_parameters({"top_p": 1.5})
