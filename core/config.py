"""Configuration management for the application."""

from pathlib import Path
from typing import Optional

try:
    from pydantic_settings import BaseSettings
except ImportError:
    from pydantic import BaseSettings  # type: ignore
from pydantic import Field

# Load .env file from project root
env_file = Path(__file__).parent.parent.parent.parent / ".env"


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    class Config:
        """Pydantic v1 configuration."""

        env_file = str(env_file) if env_file.exists() else None
        case_sensitive = False
        extra = "ignore"
        


    # Database Configuration
    database_type: str = Field(default="sqlite")  # sqlite or postgresql
    database_host: str = Field(default="localhost")
    database_port: int = Field(default=5432)
    postgres_user: str = Field(default="postgres")
    postgres_password: str = Field(default="postgres")
    postgres_db: str = Field(default="ai_feature_generator")
    sqlite_path: str = Field(default="data/app.db")
    database_pool_min: int = Field(default=5)
    database_pool_max: int = Field(default=20)

    # Redis Configuration
    redis_host: str = Field(default="localhost", env="REDIS_HOST")
    redis_port: int = Field(default=6379, env="REDIS_PORT")
    redis_db: int = Field(default=0, env="REDIS_DB")

    # ChromaDB Configuration
    chromadb_host: str = Field(default="localhost", env="CHROMADB_HOST")
    chromadb_port: int = Field(default=8000, env="CHROMADB_PORT")

    # LLM Configuration
    openai_api_key: Optional[str] = Field(default=None, env="OPENAI_API_KEY")
    openai_model: str = Field(default="gpt-4-turbo", env="OPENAI_MODEL")
    anthropic_api_key: Optional[str] = Field(default=None, env="ANTHROPIC_API_KEY")
    anthropic_model: str = Field(default="claude-opus", env="ANTHROPIC_MODEL")
    # Groq Configuration (FREE tier - 100 requests/day)
    groq_api_key: Optional[str] = Field(default=None, env="GROQ_API_KEY")
    groq_model: str = Field(default="llama-3.1-8b-instant", env="GROQ_MODEL")
    ollama_host: str = Field(default="http://localhost:11434", env="OLLAMA_HOST")
    # Default to qwen2.5:72b for Ollama Cloud, mistral for local
    ollama_model: str = Field(default="qwen2.5:72b", env="OLLAMA_MODEL")
    ollama_api_key: Optional[str] = Field(default=None, env="OLLAMA_API_KEY")
    ollama_cloud_enabled: bool = Field(default=False, env="OLLAMA_CLOUD_ENABLED")
    llm_provider: str = Field(default="ollama", env="LLM_PROVIDER")
    llm_temperature: float = Field(default=0.7, env="LLM_TEMPERATURE")
    llm_max_tokens: int = Field(default=2000, env="LLM_MAX_TOKENS")

    # Authentication
    jwt_secret_key: str = Field(default="my-jwtsecret-346234-234234-2342", env="JWT_SECRET_KEY")
    jwt_algorithm: str = Field(default="HS256", env="JWT_ALGORITHM")
    jwt_expiration_hours: int = Field(default=24, env="JWT_EXPIRATION_HOURS")
    github_client_id: Optional[str] = Field(default=None, env="GITHUB_OAUTH_CLIENT_ID")
    github_client_secret: Optional[str] = Field(default=None, env="GITHUB_OAUTH_CLIENT_SECRET")
    github_redirect_uri: str = Field(default="http://localhost:3000/auth/github/callback", env="GITHUB_OAUTH_REDIRECT_URI")

    # Application
    app_env: str = Field(default="development", env="APP_ENV")
    app_debug: bool = Field(default=True, env="DEBUG")
    app_log_level: str = Field(default="INFO", env="LOG_LEVEL")
    frontend_url: str = Field(default="http://localhost:3000", env="FRONTEND_URL")
    backend_url: str = Field(default="http://localhost:8000", env="BACKEND_URL")
    use_mock_llm: bool = Field(default=False, env="USE_MOCK_LLM")

    # Email Configuration
    smtp_host: str = Field(default="smtp.gmail.com", env="SMTP_HOST")
    smtp_port: int = Field(default=587, env="SMTP_PORT")
    smtp_user: Optional[str] = Field(default=None, env="SMTP_USER")
    smtp_password: Optional[str] = Field(default=None, env="SMTP_PASSWORD")
    smtp_from_email: str = Field(default="noreply@sdlc-automation.com", env="EMAIL_FROM")

    # Logging
    log_retention_days: int = Field(default=180, env="LOG_RETENTION_DAYS")
    log_format: str = Field(default="json", env="LOG_FORMAT")

    @property
    def database_url(self) -> str:
        """Get database URL based on database type."""
        if self.database_type == "sqlite":
            return f"sqlite:///{self.sqlite_path}"
        return (
            f"postgresql://{self.postgres_user}:{self.postgres_password}@"
            f"{self.database_host}:{self.database_port}/{self.postgres_db}"
        )

    @property
    def redis_url(self) -> str:
        """Get Redis URL."""
        return f"redis://{self.redis_host}:{self.redis_port}/{self.redis_db}"

    @property
    def chromadb_url(self) -> str:
        """Get ChromaDB URL."""
        return f"http://{self.chromadb_host}:{self.chromadb_port}"

    def validate_required_settings(self) -> None:
        """Validate that all required settings are configured."""
        errors = []

        if not self.jwt_secret_key or self.jwt_secret_key == "your_jwt_secret_key_here":
            errors.append("JWT_SECRET_KEY must be configured")

        if self.llm_provider == "openai" and not self.openai_api_key:
            errors.append("OPENAI_API_KEY must be configured when using OpenAI")

        if self.llm_provider == "anthropic" and not self.anthropic_api_key:
            errors.append("ANTHROPIC_API_KEY must be configured when using Anthropic")

        if self.llm_provider == "ollama":
            if self.ollama_cloud_enabled and not self.ollama_api_key:
                errors.append(
                    "OLLAMA_API_KEY must be configured when using Ollama Cloud"
                )
            elif not self.ollama_cloud_enabled and not self.ollama_host:
                errors.append(
                    "OLLAMA_HOST must be configured when using local Ollama"
                )

        if errors:
            raise ValueError(f"Configuration errors: {'; '.join(errors)}")


def get_settings() -> Settings:
    """Get application settings."""
    return Settings()
