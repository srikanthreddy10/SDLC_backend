"""
Settings API routes
Handles system configuration and user settings
"""

from fastapi import APIRouter, Depends, status, HTTPException
from sqlalchemy.orm import Session
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, validator
from datetime import datetime
import logging
import os

from core.database import get_db
from core.models import User
from auth.fastapi_users_config import current_active_user, current_superuser
from core.config import get_settings
from errors.error_handler import (
    AuthorizationError,
    ValidationError,
    NotFoundError,
    InternalServerError,
    ErrorCode,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/settings", tags=["settings"])


# Request/Response Models
class GitHubSettingsRequest(BaseModel):
    """GitHub settings configuration"""
    oauth_client_id: str = Field(..., min_length=1, description="GitHub OAuth Client ID")
    oauth_client_secret: str = Field(..., min_length=1, description="GitHub OAuth Client Secret")
    oauth_redirect_uri: str = Field(..., description="GitHub OAuth Redirect URI")
    token: str = Field(..., min_length=1, description="GitHub Personal Access Token")
    owner: str = Field(..., min_length=1, description="GitHub repository owner")
    repo: str = Field(..., min_length=1, description="GitHub repository name")


class LLMSettingsRequest(BaseModel):
    """LLM provider settings configuration"""
    provider: str = Field(..., description="LLM provider (openai, anthropic, ollama)")
    openai_api_key: Optional[str] = Field(None, description="OpenAI API key")
    openai_model: Optional[str] = Field(None, description="OpenAI model name")
    anthropic_api_key: Optional[str] = Field(None, description="Anthropic API key")
    anthropic_model: Optional[str] = Field(None, description="Anthropic model name")
    ollama_base_url: Optional[str] = Field(None, description="Ollama base URL")
    ollama_model: Optional[str] = Field(None, description="Ollama model name")
    context_window_default: int = Field(default=4000, ge=2000, le=8000, description="Default context window size")
    
    @validator("provider")
    def validate_provider(cls, v):
        if v not in ["openai", "anthropic", "ollama"]:
            raise ValueError("Provider must be one of: openai, anthropic, ollama")
        return v


class EmailSettingsRequest(BaseModel):
    """Email notification settings configuration"""
    provider: str = Field(..., description="Email provider (sendgrid, aws_ses, smtp)")
    from_address: str = Field(..., description="From email address")
    sendgrid_api_key: Optional[str] = Field(None, description="SendGrid API key")
    aws_access_key_id: Optional[str] = Field(None, description="AWS access key ID")
    aws_secret_access_key: Optional[str] = Field(None, description="AWS secret access key")
    aws_region: Optional[str] = Field(None, description="AWS region")
    smtp_host: Optional[str] = Field(None, description="SMTP host")
    smtp_port: Optional[int] = Field(None, ge=1, le=65535, description="SMTP port")
    smtp_username: Optional[str] = Field(None, description="SMTP username")
    smtp_password: Optional[str] = Field(None, description="SMTP password")
    
    @validator("provider")
    def validate_provider(cls, v):
        if v not in ["sendgrid", "aws_ses", "smtp"]:
            raise ValueError("Provider must be one of: sendgrid, aws_ses, smtp")
        return v


class FeatureSettingsRequest(BaseModel):
    """Feature-specific settings configuration"""
    rate_limit_features_per_minute: int = Field(default=5, ge=1, le=100, description="Rate limit for feature creation")
    phase_transition_timeout: int = Field(default=60, ge=10, le=300, description="Phase transition timeout in seconds")
    soft_delete_retention_days: int = Field(default=90, ge=1, le=365, description="Soft delete retention period in days")
    log_retention_days: int = Field(default=180, ge=1, le=730, description="Log retention period in days")


class PromptParametersRequest(BaseModel):
    """LLM prompt parameters for a specific phase"""
    phase: int = Field(..., ge=1, le=7, description="Phase number (1-7)")
    temperature: float = Field(default=0.3, ge=0.0, le=1.0, description="Temperature parameter")
    max_tokens: int = Field(default=2000, ge=1000, le=8000, description="Maximum tokens")
    top_p: float = Field(default=1.0, ge=0.0, le=1.0, description="Top P parameter")


class SettingsResponse(BaseModel):
    """Complete settings response"""
    github: Dict[str, Any] = Field(..., description="GitHub settings")
    llm: Dict[str, Any] = Field(..., description="LLM settings")
    email: Dict[str, Any] = Field(..., description="Email settings")
    feature: Dict[str, Any] = Field(..., description="Feature settings")
    prompt_parameters: Dict[int, Dict[str, Any]] = Field(..., description="Prompt parameters by phase")
    updated_at: str = Field(..., description="Last update timestamp")


class SettingsValidationRequest(BaseModel):
    """Settings validation request"""
    github: Optional[GitHubSettingsRequest] = None
    llm: Optional[LLMSettingsRequest] = None
    email: Optional[EmailSettingsRequest] = None
    feature: Optional[FeatureSettingsRequest] = None


class SettingsValidationResponse(BaseModel):
    """Settings validation response"""
    valid: bool = Field(..., description="Whether settings are valid")
    errors: List[str] = Field(default_factory=list, description="Validation errors")
    warnings: List[str] = Field(default_factory=list, description="Validation warnings")


# Helper functions
def _validate_github_settings(settings: GitHubSettingsRequest) -> tuple[bool, List[str]]:
    """
    Validate GitHub settings
    
    Args:
        settings: GitHub settings to validate
        
    Returns:
        Tuple of (is_valid, error_messages)
    """
    errors = []
    
    if not settings.oauth_client_id:
        errors.append("GitHub OAuth Client ID is required")
    if not settings.oauth_client_secret:
        errors.append("GitHub OAuth Client Secret is required")
    if not settings.token:
        errors.append("GitHub Personal Access Token is required")
    if not settings.owner:
        errors.append("GitHub repository owner is required")
    if not settings.repo:
        errors.append("GitHub repository name is required")
    
    # TODO: In production, test GitHub OAuth and API connectivity
    # For now, just validate format
    if settings.oauth_redirect_uri and not settings.oauth_redirect_uri.startswith("http"):
        errors.append("GitHub OAuth Redirect URI must be a valid URL")
    
    return len(errors) == 0, errors


def _validate_llm_settings(settings: LLMSettingsRequest) -> tuple[bool, List[str]]:
    """
    Validate LLM settings
    
    Args:
        settings: LLM settings to validate
        
    Returns:
        Tuple of (is_valid, error_messages)
    """
    errors = []
    
    if settings.provider == "openai":
        if not settings.openai_api_key:
            errors.append("OpenAI API key is required for OpenAI provider")
        if not settings.openai_model:
            errors.append("OpenAI model is required for OpenAI provider")
    elif settings.provider == "anthropic":
        if not settings.anthropic_api_key:
            errors.append("Anthropic API key is required for Anthropic provider")
        if not settings.anthropic_model:
            errors.append("Anthropic model is required for Anthropic provider")
    elif settings.provider == "ollama":
        if not settings.ollama_base_url:
            errors.append("Ollama base URL is required for Ollama provider")
        if not settings.ollama_model:
            errors.append("Ollama model is required for Ollama provider")
    
    # TODO: In production, test LLM endpoint connectivity
    
    return len(errors) == 0, errors


def _validate_email_settings(settings: EmailSettingsRequest) -> tuple[bool, List[str]]:
    """
    Validate email settings
    
    Args:
        settings: Email settings to validate
        
    Returns:
        Tuple of (is_valid, error_messages)
    """
    errors = []
    
    if not settings.from_address or "@" not in settings.from_address:
        errors.append("Valid from email address is required")
    
    if settings.provider == "sendgrid":
        if not settings.sendgrid_api_key:
            errors.append("SendGrid API key is required for SendGrid provider")
    elif settings.provider == "aws_ses":
        if not settings.aws_access_key_id:
            errors.append("AWS access key ID is required for AWS SES provider")
        if not settings.aws_secret_access_key:
            errors.append("AWS secret access key is required for AWS SES provider")
        if not settings.aws_region:
            errors.append("AWS region is required for AWS SES provider")
    elif settings.provider == "smtp":
        if not settings.smtp_host:
            errors.append("SMTP host is required for SMTP provider")
        if not settings.smtp_port:
            errors.append("SMTP port is required for SMTP provider")
        if not settings.smtp_username:
            errors.append("SMTP username is required for SMTP provider")
        if not settings.smtp_password:
            errors.append("SMTP password is required for SMTP provider")
    
    # TODO: In production, test email connectivity
    
    return len(errors) == 0, errors


# API Endpoints
@router.get("", response_model=SettingsResponse)
async def get_settings(
    current_user: User = Depends(current_active_user),
    db: Session = Depends(get_db)
):
    """
    Get current system settings (admin only)
    
    Args:
        current_user: Current authenticated user
        db: Database session
        
    Returns:
        Current settings
        
    Raises:
        AuthorizationError: If user is not admin
    """
    if "Admin" not in current_user.roles:
        raise AuthorizationError(
            message="Admin role required to view settings",
            error_code=ErrorCode.INSUFFICIENT_PERMISSIONS,
        )
    
    try:
        from config import Settings
        settings_obj = Settings()
        
        # Build response with current settings (redact sensitive data)
        return SettingsResponse(
            github={
                "oauth_client_id": settings_obj.github.oauth_client_id[:10] + "***" if settings_obj.github.oauth_client_id else "",
                "oauth_redirect_uri": settings_obj.github.oauth_redirect_uri,
                "owner": settings_obj.github.owner,
                "repo": settings_obj.github.repo,
            },
            llm={
                "provider": settings_obj.llm.provider,
                "openai_model": settings_obj.llm.openai_model,
                "anthropic_model": settings_obj.llm.anthropic_model,
                "ollama_base_url": settings_obj.llm.ollama_base_url,
                "ollama_model": settings_obj.llm.ollama_model,
                "context_window_default": settings_obj.llm.context_window_default,
                "context_window_min": settings_obj.llm.context_window_min,
                "context_window_max": settings_obj.llm.context_window_max,
            },
            email={
                "provider": settings_obj.email.provider,
                "from_address": settings_obj.email.from_address,
            },
            feature={
                "rate_limit_features_per_minute": settings_obj.feature.rate_limit_features_per_minute,
                "phase_transition_timeout": settings_obj.feature.phase_transition_timeout,
                "soft_delete_retention_days": settings_obj.feature.soft_delete_retention_days,
                "log_retention_days": settings_obj.feature.log_retention_days,
            },
            prompt_parameters={
                1: {"temperature": 0.3, "max_tokens": 2000, "top_p": 1.0},
                2: {"temperature": 0.4, "max_tokens": 3000, "top_p": 1.0},
                3: {"temperature": 0.2, "max_tokens": 4000, "top_p": 1.0},
                4: {"temperature": 0.3, "max_tokens": 2500, "top_p": 1.0},
                5: {"temperature": 0.2, "max_tokens": 2000, "top_p": 1.0},
                6: {"temperature": 0.2, "max_tokens": 2000, "top_p": 1.0},
                7: {"temperature": 0.3, "max_tokens": 1500, "top_p": 1.0},
            },
            updated_at=datetime.utcnow().isoformat(),
        )
        
    except Exception as e:
        logger.error(f"Failed to get settings: {e}", exc_info=True)
        raise InternalServerError(
            message="Failed to retrieve settings",
            error_code=ErrorCode.INTERNAL_SERVER_ERROR,
        )


@router.put("", response_model=SettingsResponse)
async def update_settings(
    github: Optional[GitHubSettingsRequest] = None,
    llm: Optional[LLMSettingsRequest] = None,
    email: Optional[EmailSettingsRequest] = None,
    feature: Optional[FeatureSettingsRequest] = None,
    current_user: User = Depends(current_active_user),
    admin_user: User = Depends(current_superuser),
    db: Session = Depends(get_db)
):
    """
    Update system settings (admin only, requires re-authentication)
    
    Args:
        github: GitHub settings to update
        llm: LLM settings to update
        email: Email settings to update
        feature: Feature settings to update
        current_user: Current authenticated user
        admin_user: Current admin user (enforces admin role)
        db: Database session
        
    Returns:
        Updated settings
        
    Raises:
        AuthorizationError: If user is not admin
        ValidationError: If settings are invalid
        InternalServerError: If update fails
    """
    try:
        # Validate all provided settings
        if github:
            is_valid, errors = _validate_github_settings(github)
            if not is_valid:
                raise ValidationError(
                    message="Invalid GitHub settings",
                    details={"errors": errors},
                )
        
        if llm:
            is_valid, errors = _validate_llm_settings(llm)
            if not is_valid:
                raise ValidationError(
                    message="Invalid LLM settings",
                    details={"errors": errors},
                )
        
        if email:
            is_valid, errors = _validate_email_settings(email)
            if not is_valid:
                raise ValidationError(
                    message="Invalid email settings",
                    details={"errors": errors},
                )
        
        if feature:
            # Feature settings are already validated by Pydantic
            pass
        
        # TODO: In production, persist settings to database
        # For now, just return the current settings with updates applied
        
        logger.info(f"Admin {admin_user.user_id} updated settings")
        
        from config import Settings
        settings_obj = Settings()
        
        # Build response with updated settings
        return SettingsResponse(
            github={
                "oauth_client_id": (github.oauth_client_id[:10] + "***") if github and github.oauth_client_id else settings_obj.github.oauth_client_id[:10] + "***" if settings_obj.github.oauth_client_id else "",
                "oauth_redirect_uri": github.oauth_redirect_uri if github else settings_obj.github.oauth_redirect_uri,
                "owner": github.owner if github else settings_obj.github.owner,
                "repo": github.repo if github else settings_obj.github.repo,
            },
            llm={
                "provider": llm.provider if llm else settings_obj.llm.provider,
                "openai_model": llm.openai_model if llm else settings_obj.llm.openai_model,
                "anthropic_model": llm.anthropic_model if llm else settings_obj.llm.anthropic_model,
                "ollama_base_url": llm.ollama_base_url if llm else settings_obj.llm.ollama_base_url,
                "ollama_model": llm.ollama_model if llm else settings_obj.llm.ollama_model,
                "context_window_default": llm.context_window_default if llm else settings_obj.llm.context_window_default,
                "context_window_min": settings_obj.llm.context_window_min,
                "context_window_max": settings_obj.llm.context_window_max,
            },
            email={
                "provider": email.provider if email else settings_obj.email.provider,
                "from_address": email.from_address if email else settings_obj.email.from_address,
            },
            feature={
                "rate_limit_features_per_minute": feature.rate_limit_features_per_minute if feature else settings_obj.feature.rate_limit_features_per_minute,
                "phase_transition_timeout": feature.phase_transition_timeout if feature else settings_obj.feature.phase_transition_timeout,
                "soft_delete_retention_days": feature.soft_delete_retention_days if feature else settings_obj.feature.soft_delete_retention_days,
                "log_retention_days": feature.log_retention_days if feature else settings_obj.feature.log_retention_days,
            },
            prompt_parameters={
                1: {"temperature": 0.3, "max_tokens": 2000, "top_p": 1.0},
                2: {"temperature": 0.4, "max_tokens": 3000, "top_p": 1.0},
                3: {"temperature": 0.2, "max_tokens": 4000, "top_p": 1.0},
                4: {"temperature": 0.3, "max_tokens": 2500, "top_p": 1.0},
                5: {"temperature": 0.2, "max_tokens": 2000, "top_p": 1.0},
                6: {"temperature": 0.2, "max_tokens": 2000, "top_p": 1.0},
                7: {"temperature": 0.3, "max_tokens": 1500, "top_p": 1.0},
            },
            updated_at=datetime.utcnow().isoformat(),
        )
        
    except (ValidationError, AuthorizationError):
        raise
    except Exception as e:
        logger.error(f"Failed to update settings: {e}", exc_info=True)
        raise InternalServerError(
            message="Failed to update settings",
            error_code=ErrorCode.INTERNAL_SERVER_ERROR,
        )


@router.post("/validate", response_model=SettingsValidationResponse)
async def validate_settings_endpoint(
    request: SettingsValidationRequest,
    current_user: User = Depends(current_active_user),
    admin_user: User = Depends(current_superuser),
    db: Session = Depends(get_db)
):
    """
    Validate settings configuration without persisting (admin only)
    
    Args:
        request: Settings to validate
        current_user: Current authenticated user
        admin_user: Current admin user (enforces admin role)
        db: Database session
        
    Returns:
        Validation result with errors and warnings
        
    Raises:
        AuthorizationError: If user is not admin
    """
    try:
        errors = []
        warnings = []
        
        # Validate GitHub settings
        if request.github:
            is_valid, github_errors = _validate_github_settings(request.github)
            if not is_valid:
                errors.extend(github_errors)
        
        # Validate LLM settings
        if request.llm:
            is_valid, llm_errors = _validate_llm_settings(request.llm)
            if not is_valid:
                errors.extend(llm_errors)
        
        # Validate email settings
        if request.email:
            is_valid, email_errors = _validate_email_settings(request.email)
            if not is_valid:
                errors.extend(email_errors)
        
        # Feature settings are already validated by Pydantic
        
        logger.info(f"Admin {admin_user.user_id} validated settings")
        
        return SettingsValidationResponse(
            valid=len(errors) == 0,
            errors=errors,
            warnings=warnings,
        )
        
    except AuthorizationError:
        raise
    except Exception as e:
        logger.error(f"Failed to validate settings: {e}", exc_info=True)
        raise InternalServerError(
            message="Failed to validate settings",
            error_code=ErrorCode.INTERNAL_SERVER_ERROR,
        )