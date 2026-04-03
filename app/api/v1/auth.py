import logging
import re

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm
from jose import JWTError, jwt
from pydantic import BaseModel, EmailStr, Field, validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.redis import redis_client
from app.core.security import (
    ALGORITHM,
    SECRET_KEY,
    create_access_token,
    create_refresh_token,
    get_password_hash,
    verify_password,
)
from app.db.session import get_db
from app.models.user import User, UserRole
from app.services.auth_service import get_current_user
from app.services.rate_limit_service import check_auth_limit

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth", tags=["auth"])


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=8)

    @validator("password")
    def validate_password(cls, v):
        if not re.search(r"[a-z]", v):
            raise ValueError("Password must contain at least one lowercase letter")
        if not re.search(r"[A-Z]", v):
            raise ValueError("Password must contain at least one uppercase letter")
        if not re.search(r"\d", v):
            raise ValueError("Password must contain at least one number")
        return v


class Token(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str


class RefreshTokenRequest(BaseModel):
    refresh_token: str


@router.post("/register", response_model=dict)
async def register(
    request: Request,
    data: UserCreate,
    db: AsyncSession = Depends(get_db),
):
    try:
        client_ip = request.client.host if request.client else "unknown"
        if not await check_auth_limit(client_ip):
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many registration attempts. Try again in 15 minutes.",
            )
        query = select(User).where(User.email == data.email)
        result = await db.execute(query)
        if result.scalar_one_or_none():
            raise HTTPException(status_code=400, detail="Email already registered")
        hashed_password = await get_password_hash(data.password)
        new_user = User(
            email=data.email,
            hashed_password=hashed_password,
            role=UserRole.user,
            is_active=True,
        )
        db.add(new_user)
        await db.commit()
        return {"message": "User registered successfully"}
    except HTTPException:
        raise
    except Exception:
        logger.error("Registration failed", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/login", response_model=Token)
async def login(
    request: Request,
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(get_db),
):
    try:
        client_ip = request.client.host if request.client else "unknown"
        if not await check_auth_limit(client_ip):
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many login attempts. Try again in 15 minutes.",
            )
        query = select(User).where(User.email == form_data.username)
        result = await db.execute(query)
        user = result.scalar_one_or_none()
        if not user or not await verify_password(
            form_data.password, getattr(user, "hashed_password", "")
        ):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Incorrect email or password",
                headers={"WWW-Authenticate": "Bearer"},
            )
        access_token = create_access_token(subject=user.id)
        refresh_token = create_refresh_token(subject=user.id)
        await redis_client.setex(
            f"refresh_token:{refresh_token}", 7 * 86400, str(user.id)
        )
        return {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "token_type": "bearer",
        }
    except HTTPException:
        raise
    except Exception:
        logger.error("Login failed", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/refresh", response_model=Token)
async def refresh(data: RefreshTokenRequest):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        user_id_str = await redis_client.get(f"refresh_token:{data.refresh_token}")
        if not user_id_str:
            raise credentials_exception
        await redis_client.delete(f"refresh_token:{data.refresh_token}")
        payload = jwt.decode(data.refresh_token, SECRET_KEY, algorithms=[ALGORITHM])
        token_type = payload.get("type")
        user_id_jwt = payload.get("sub")
        if token_type != "refresh":
            raise credentials_exception
        if user_id_jwt is None or str(user_id_jwt) != str(user_id_str):
            raise credentials_exception
        access_token = create_access_token(subject=user_id_str)
        new_refresh_token = create_refresh_token(subject=user_id_str)
        await redis_client.setex(
            f"refresh_token:{new_refresh_token}", 7 * 86400, user_id_str
        )
        return {
            "access_token": access_token,
            "refresh_token": new_refresh_token,
            "token_type": "bearer",
        }
    except JWTError:
        raise credentials_exception
    except HTTPException:
        raise
    except Exception:
        logger.error("Refresh failed", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/me", response_model=dict)
async def get_me(current_user: User = Depends(get_current_user)):
    """Return current user profile including business association."""
    return {
        "id": str(current_user.id),
        "email": current_user.email,
        "role": current_user.role.value,
        "business_id": str(current_user.business_id) if current_user.business_id else None,
        "is_active": current_user.is_active,
    }
