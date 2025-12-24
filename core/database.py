"""Database connection and session management."""

from pathlib import Path
from typing import AsyncGenerator, Generator

from sqlalchemy import create_engine
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import Session, sessionmaker

from core.config import get_settings

settings = get_settings()


def _create_engine():
    """Create database engine based on database type."""
    if settings.database_type == "sqlite":
        # Ensure SQLite directory exists
        db_path = Path(settings.sqlite_path)
        db_path.parent.mkdir(parents=True, exist_ok=True)
        return create_engine(
            settings.database_url,
            connect_args={"check_same_thread": False},
            echo=settings.app_debug,
        )
    # PostgreSQL with connection pooling
    return create_engine(
        settings.database_url,
        pool_size=settings.database_pool_min,
        max_overflow=settings.database_pool_max - settings.database_pool_min,
        pool_pre_ping=True,
        echo=settings.app_debug,
    )


def _create_async_engine():
    """Create async database engine for FastAPI-Users."""
    if settings.database_type == "sqlite":
        # SQLite async URL
        db_path = Path(settings.sqlite_path)
        db_path.parent.mkdir(parents=True, exist_ok=True)
        async_url = f"sqlite+aiosqlite:///{db_path}"
        return create_async_engine(
            async_url,
            connect_args={"check_same_thread": False},
            echo=settings.app_debug,
        )
    # PostgreSQL async URL
    async_url = settings.database_url.replace("postgresql://", "postgresql+asyncpg://")
    return create_async_engine(
        async_url,
        pool_size=settings.database_pool_min,
        max_overflow=settings.database_pool_max - settings.database_pool_min,
        pool_pre_ping=True,
        echo=settings.app_debug,
    )


engine = _create_engine()
async_engine = _create_async_engine()

# Create session factories
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
AsyncSessionLocal = async_sessionmaker(
    async_engine, class_=AsyncSession, expire_on_commit=False
)


def init_db() -> None:
    """Initialize database tables and apply migrations."""
    from core.models import Base
    from sqlalchemy import inspect, text
    
    # Create all tables
    Base.metadata.create_all(bind=engine)
    
    # Apply migrations for existing tables
    _apply_migrations()


def _apply_migrations() -> None:
    """Apply database migrations for schema updates."""
    from sqlalchemy import inspect, text
    import uuid
    
    db = SessionLocal()
    try:
        inspector = inspect(engine)
        
        # Check if user table exists
        if "user" in inspector.get_table_names():
            columns = [col["name"] for col in inspector.get_columns("user")]
            
            # Add FastAPI-Users required columns
            # Add id column if it doesn't exist (FastAPI-Users primary key)
            if "id" not in columns:
                try:
                    if settings.database_type == "sqlite":
                        # For existing users, generate UUIDs from user_id
                        db.execute(text("ALTER TABLE user ADD COLUMN id TEXT"))
                        # Update existing rows with UUID values
                        db.execute(text("UPDATE user SET id = user_id WHERE id IS NULL"))
                        db.commit()
                    else:  # PostgreSQL
                        db.execute(text("ALTER TABLE \"user\" ADD COLUMN id UUID"))
                        db.execute(text("UPDATE \"user\" SET id = user_id::uuid WHERE id IS NULL"))
                        db.commit()
                except Exception as e:
                    print(f"Migration warning: Could not add id column: {e}")
                    db.rollback()
            
            # Add hashed_password column if it doesn't exist
            if "hashed_password" not in columns:
                try:
                    if settings.database_type == "sqlite":
                        db.execute(text("ALTER TABLE user ADD COLUMN hashed_password VARCHAR(255)"))
                        # Copy from password_hash if it exists
                        if "password_hash" in columns:
                            db.execute(text("UPDATE user SET hashed_password = password_hash WHERE hashed_password IS NULL"))
                    else:  # PostgreSQL
                        db.execute(text("ALTER TABLE \"user\" ADD COLUMN hashed_password VARCHAR(255)"))
                        if "password_hash" in columns:
                            db.execute(text("UPDATE \"user\" SET hashed_password = password_hash WHERE hashed_password IS NULL"))
                    db.commit()
                except Exception as e:
                    print(f"Migration warning: Could not add hashed_password column: {e}")
                    db.rollback()
            
            # Add is_superuser column if it doesn't exist
            if "is_superuser" not in columns:
                try:
                    if settings.database_type == "sqlite":
                        db.execute(text("ALTER TABLE user ADD COLUMN is_superuser BOOLEAN DEFAULT 0"))
                    else:  # PostgreSQL
                        db.execute(text("ALTER TABLE \"user\" ADD COLUMN is_superuser BOOLEAN DEFAULT FALSE"))
                    db.commit()
                except Exception as e:
                    print(f"Migration warning: Could not add is_superuser column: {e}")
                    db.rollback()
            
            # Add is_verified column if it doesn't exist
            if "is_verified" not in columns:
                try:
                    if settings.database_type == "sqlite":
                        db.execute(text("ALTER TABLE user ADD COLUMN is_verified BOOLEAN DEFAULT 0"))
                    else:  # PostgreSQL
                        db.execute(text("ALTER TABLE \"user\" ADD COLUMN is_verified BOOLEAN DEFAULT FALSE"))
                    db.commit()
                except Exception as e:
                    print(f"Migration warning: Could not add is_verified column: {e}")
                    db.rollback()
            
            # Add github_id column if it doesn't exist
            if "github_id" not in columns:
                try:
                    if settings.database_type == "sqlite":
                        db.execute(text("ALTER TABLE user ADD COLUMN github_id VARCHAR(255)"))
                    else:  # PostgreSQL
                        db.execute(text("ALTER TABLE \"user\" ADD COLUMN github_id VARCHAR(255)"))
                    db.commit()
                except Exception as e:
                    print(f"Migration warning: Could not add github_id column: {e}")
                    db.rollback()
            
            # Update is_active to BOOLEAN if it's VARCHAR
            if "is_active" in columns:
                col_type = str(inspector.get_columns("user")[columns.index("is_active")]["type"])
                if "VARCHAR" in col_type or "TEXT" in col_type:
                    try:
                        if settings.database_type == "sqlite":
                            # SQLite doesn't support ALTER COLUMN, need to recreate table
                            pass
                        else:  # PostgreSQL
                            db.execute(text("ALTER TABLE \"user\" ALTER COLUMN is_active TYPE BOOLEAN USING (is_active::boolean)"))
                            db.commit()
                    except Exception as e:
                        print(f"Migration warning: Could not update is_active type: {e}")
                        db.rollback()
    
    except Exception as e:
        print(f"Migration error: {e}")
        # Migration might fail, which is fine
        pass
    finally:
        db.close()


def get_db() -> Generator[Session, None, None]:
    """Get database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


async def get_async_session() -> AsyncGenerator[AsyncSession, None]:
    """Get async database session for FastAPI-Users."""
    session = AsyncSessionLocal()
    try:
        yield session
    finally:
        await session.close()
