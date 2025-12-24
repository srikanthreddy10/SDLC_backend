"""
Pytest configuration and fixtures for backend tests
"""

import os
import sys
import pytest
import asyncio
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import StaticPool
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from unittest.mock import MagicMock, patch

# Add parent directory to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

# Set test environment variables before importing anything
os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["REDIS_URL"] = "redis://localhost:6379/1"
os.environ["JWT_SECRET_KEY"] = "test-secret-key-for-testing-only"
os.environ["JWT_ALGORITHM"] = "HS256"
os.environ["FRONTEND_URL"] = "http://localhost:3000"
os.environ["LOG_LEVEL"] = "DEBUG"
os.environ["APP_DEBUG"] = "true"
os.environ["LLM_PROVIDER"] = "openai"
os.environ["OPENAI_API_KEY"] = "test-key"
os.environ["ENCRYPTION_KEY"] = "test-encryption-key-32-chars-long!"
os.environ["GITHUB_TOKEN"] = "test-github-token"
os.environ["GITHUB_OWNER"] = "test-owner"
os.environ["GITHUB_REPO"] = "test-repo"
os.environ["N8N_WEBHOOK_URL"] = "http://localhost:5678/webhook"
os.environ["N8N_API_KEY"] = "test-n8n-key"
os.environ["SENDGRID_API_KEY"] = "test-sendgrid-key"
os.environ["EMAIL_FROM"] = "test@example.com"
os.environ["CHROMADB_HOST"] = "localhost"
os.environ["CHROMADB_PORT"] = "8000"
os.environ["PINECONE_API_KEY"] = "test-pinecone-key"
os.environ["PINECONE_ENVIRONMENT"] = "us-west1-gcp"

from core.models import Base
from core.database import get_db, get_async_session


@pytest.fixture(scope="session")
def engine():
    """Create test database engine"""
    from sqlalchemy.pool import NullPool
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        echo=False,
    )
    
    # Create tables with SQLite-compatible types
    with engine.begin() as conn:
        # Create user table manually for SQLite compatibility
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS "user" (
                id TEXT PRIMARY KEY,
                email VARCHAR(255) UNIQUE NOT NULL,
                hashed_password VARCHAR(255) NOT NULL,
                is_active BOOLEAN DEFAULT 1 NOT NULL,
                is_superuser BOOLEAN DEFAULT 0 NOT NULL,
                is_verified BOOLEAN DEFAULT 0 NOT NULL,
                user_id VARCHAR(36) UNIQUE,
                github_username VARCHAR(255) UNIQUE,
                github_id VARCHAR(255) UNIQUE,
                password_hash VARCHAR(255),
                roles VARCHAR(255) DEFAULT 'user' NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL
            )
        """))
    
    return engine


@pytest.fixture(scope="session")
def async_engine():
    """Create test async database engine"""
    async_engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        echo=False,
    )
    return async_engine


@pytest.fixture(scope="function")
def db(engine):
    """Create test database session"""
    connection = engine.connect()
    transaction = connection.begin()
    session = sessionmaker(autocommit=False, autoflush=False, bind=connection)()

    yield session

    session.close()
    transaction.rollback()
    connection.close()


@pytest.fixture
def client(db: Session):
    """Create test client - only import app when needed"""
    from fastapi.testclient import TestClient
    from main import app
    
    def override_get_db():
        try:
            yield db
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db

    yield TestClient(app)
    
    app.dependency_overrides.clear()
