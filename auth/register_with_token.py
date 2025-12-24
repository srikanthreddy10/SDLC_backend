"""
Custom registration router that returns JWT token
Overrides FastAPI-Users default registration to include token in response
"""

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi_users.exceptions import UserAlreadyExists
from pydantic import BaseModel

from auth.fastapi_users_config import get_user_manager, UserManager, jwt_strategy
from auth.schemas import UserCreate, UserRead


class UserReadWithToken(BaseModel):
    """User response with JWT token"""
    id: str
    email: str
    is_active: bool
    is_verified: bool
    is_superuser: bool
    github_username: str | None
    roles: str
    created_at: str
    updated_at: str
    access_token: str
    token_type: str = "bearer"
    
    class Config:
        from_attributes = True


def get_register_router_with_token() -> APIRouter:
    """
    Get custom registration router that returns JWT token.
    
    This replaces FastAPI-Users' default registration router to include
    the JWT token in the response, eliminating the need for a separate login call.
    """
    router = APIRouter()

    @router.post(
        "/register",
        response_model=UserReadWithToken,
        status_code=status.HTTP_201_CREATED,
        name="register:register",
        summary="Register a new user",
        description="Register a new user account and receive JWT token for immediate authentication",
    )
    async def register(
        request: Request,
        user_create: UserCreate,
        user_manager: UserManager = Depends(get_user_manager),
    ):
        """
        Register a new user and return JWT token.
        
        This endpoint combines registration and authentication in a single operation,
        following best practices for user onboarding.
        
        Args:
            request: FastAPI request object
            user_create: User registration data (email, password)
            user_manager: FastAPI-Users user manager
            
        Returns:
            UserReadWithToken: User data with JWT token
            
        Raises:
            HTTPException: 400 if user already exists or validation fails
        """
        print(f"Registration endpoint called with: {user_create}")
        print(f"User manager: {user_manager}")
        try:
            # Create the user
            user = await user_manager.create(user_create, safe=True, request=request)
            
            # Generate JWT token for the new user
            token = await jwt_strategy.write_token(user)
            
            # Convert user to dict and add token
            user_dict = UserRead.model_validate(user).model_dump()
            user_dict["access_token"] = token
            user_dict["token_type"] = "bearer"
            
            # Convert datetime objects to strings for JSON serialization
            user_dict["created_at"] = str(user_dict["created_at"])
            user_dict["updated_at"] = str(user_dict["updated_at"])
            user_dict["id"] = str(user_dict["id"])
            
            return user_dict
            
        except UserAlreadyExists:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="REGISTER_USER_ALREADY_EXISTS",
            )
        except Exception as e:
            import traceback
            print(f"Registration error: {e}")
            print(traceback.format_exc())
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(e),
            )
    
    return router
