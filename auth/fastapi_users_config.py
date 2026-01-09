"""FastAPI-Users configuration and setup."""

from typing import Optional
from uuid import UUID

from fastapi import Depends, Request
from fastapi_users import FastAPIUsers, BaseUserManager
from fastapi_users.authentication import AuthenticationBackend, JWTStrategy
from fastapi_users.authentication.transport.bearer import BearerTransport
from fastapi_users_db_sqlalchemy import SQLAlchemyUserDatabase
from sqlalchemy.ext.asyncio import AsyncSession

from auth.schemas import UserCreate, UserRead, UserUpdate
from core.config import get_settings
from core.database import get_async_session
from core.models import User

settings = get_settings()


class CompatibleSQLAlchemyUserDatabase(SQLAlchemyUserDatabase):
    """Compatible SQLAlchemy user database."""
    
    async def create(self, create_dict):
        """Create user - handles password field mapping.
        
        The UserManager passes the hashed password in the 'password' field,
        but our User model expects 'hashed_password'.
        """
        # Convert to dict if needed
        if hasattr(create_dict, 'dict'):
            create_dict = create_dict.dict()
        elif hasattr(create_dict, 'model_dump'):
            create_dict = create_dict.model_dump()
        else:
            create_dict = dict(create_dict)
        
        # Map 'password' to 'hashed_password' (password is already hashed by UserManager)
        if 'password' in create_dict:
            create_dict['hashed_password'] = create_dict.pop('password')
        
        # Generate user_id for backward compatibility (legacy field)
        # Some database schemas have NOT NULL constraint on user_id
        if 'user_id' not in create_dict or create_dict['user_id'] is None:
            # Use the same UUID as id for user_id (convert to string)
            if 'id' in create_dict and create_dict['id']:
                create_dict['user_id'] = str(create_dict['id'])
            else:
                # Generate a new UUID if id is not set
                from uuid import uuid4
                new_id = uuid4()
                create_dict['id'] = new_id
                create_dict['user_id'] = str(new_id)
        
        # Create user
        user = self.user_table(**create_dict)
        self.session.add(user)
        await self.session.commit()
        await self.session.refresh(user)
        return user


# Database dependency - MUST use Depends() for proper injection
async def get_user_db(session: AsyncSession = Depends(get_async_session)):
    """Get user database instance.

    Args:
        session: Async database session (injected via Depends)

    Yields:
        CompatibleSQLAlchemyUserDatabase instance
    """
    print(f"get_user_db called with session: {session}")
    yield CompatibleSQLAlchemyUserDatabase(session, User)


# User Manager
class UserManager(BaseUserManager[User, UUID]):
    """User manager for handling user operations."""
    
    reset_password_token_secret = settings.jwt_secret_key
    verification_token_secret = settings.jwt_secret_key

    async def on_after_register(self, user: User, request: Optional[Request] = None):
        """Called after a user registers."""
        print(f"User {user.id} has registered.")

    async def on_after_forgot_password(
        self, user: User, token: str, request: Optional[Request] = None
    ):
        """Called after a user requests password reset."""
        print(f"User {user.id} has forgot their password. Reset token: {token}")

    async def on_after_request_verify(
        self, user: User, token: str, request: Optional[Request] = None
    ):
        """Called after a user requests verification."""
        print(f"Verification requested for user {user.id}. Verification token: {token}")
    
    async def validate_password(self, password: str, user: User | UserCreate) -> None:
        """Validate password - ensure it meets requirements."""
        if len(password) < 8:
            raise ValueError("Password must be at least 8 characters")
        return None
    
    def parse_id(self, value: any) -> UUID:
        """Parse user ID from string to UUID.
        
        This method is required by FastAPI-Users to convert the user ID
        from the JWT token (string) into the proper type (UUID).
        
        Args:
            value: User ID as string or UUID
            
        Returns:
            UUID object
            
        Raises:
            ValueError: If value cannot be converted to UUID
        """
        if isinstance(value, UUID):
            return value
        try:
            return UUID(value)
        except (ValueError, AttributeError, TypeError) as e:
            raise ValueError(f"Invalid user ID format: {value}") from e


async def get_user_manager(user_db: SQLAlchemyUserDatabase = Depends(get_user_db)):
    """Get user manager instance.
    
    Args:
        user_db: User database instance (injected via Depends)
        
    Yields:
        UserManager instance
    """
    print(f"get_user_manager called with user_db: {user_db}")
    yield UserManager(user_db)


# JWT Strategy
jwt_strategy = JWTStrategy(
    secret=settings.jwt_secret_key,
    lifetime_seconds=settings.jwt_expiration_hours * 3600,
    algorithm=settings.jwt_algorithm,
)

# Bearer Transport
bearer_transport = BearerTransport(tokenUrl="/api/auth/jwt/login")

# Authentication Backend
auth_backend = AuthenticationBackend(
    name="jwt",
    transport=bearer_transport,
    get_strategy=lambda: jwt_strategy,
)

# FastAPI Users Instance
fastapi_users = FastAPIUsers[User, UUID](
    get_user_manager,
    [auth_backend],
)

# Dependency shortcuts
current_user = fastapi_users.current_user()
current_active_user = fastapi_users.current_user(active=True)
current_superuser = fastapi_users.current_user(superuser=True)

# Debug version of current_active_user
async def debug_current_active_user(user: User = Depends(current_user)) -> User:
    """Debug version of current_active_user that provides better error messages."""
    print(f"[DEBUG] debug_current_active_user called")
    print(f"[DEBUG] User: {user.id} ({user.email})")
    print(f"[DEBUG] User is_active: {user.is_active}")
    print(f"[DEBUG] User is_verified: {user.is_verified}")
    print(f"[DEBUG] User is_superuser: {user.is_superuser}")
    
    if not user.is_active:
        print(f"[DEBUG] User is not active - this will cause 403")
        from fastapi import HTTPException, status
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User is not active"
        )
    
    return user
