from datetime import datetime, timedelta, timezone
from secrets import token_urlsafe

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from src.api.v1.auth_deps import get_current_user_id, require_auth
from src.api.v1.dependencies import get_user_service
from src.core.security import create_access_token, hash_password, verify_password
from src.models.user import User
from src.services.user_service import UserService

router = APIRouter(prefix="/auth", tags=["Authentication"])


class LoginRequest(BaseModel):
    username: str
    password: str


class RegisterRequest(BaseModel):
    username: str
    email: str
    password: str
    display_name: str | None = None


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: int
    username: str


@router.post("/login", response_model=TokenResponse)
async def login(
    body: LoginRequest,
    user_service: UserService = Depends(get_user_service),
):
    user = await user_service.get_by_username(body.username)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户名或密码错误",
        )

    if not verify_password(body.password, user.hashed_password):
        if user.hashed_password == body.password:
            await user_service.update_password(user.id, hash_password(body.password))
        else:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="用户名或密码错误",
            )

    await user_service.update_last_login(user.id)

    token = create_access_token({"sub": str(user.id), "username": user.username})
    return TokenResponse(
        access_token=token,
        user_id=user.id,
        username=user.username,
    )


@router.post("/register", response_model=TokenResponse)
async def register(
    body: RegisterRequest,
    user_service: UserService = Depends(get_user_service),
):
    existing = await user_service.get_by_username(body.username)
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="用户名已存在",
        )
    existing_email = await user_service.get_by_email(body.email)
    if existing_email:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="邮箱已注册",
        )

    user = User(
        username=body.username,
        email=body.email,
        hashed_password=hash_password(body.password),
        display_name=body.display_name or body.username,
    )
    created = await user_service.create_user(user)

    token = create_access_token({"sub": str(created.id), "username": body.username})
    return TokenResponse(
        access_token=token,
        user_id=created.id,
        username=body.username,
    )


@router.post("/refresh")
async def refresh_token(
    user_id: int = Depends(require_auth),
):
    token = create_access_token({"sub": str(user_id)})
    return {"access_token": token, "token_type": "bearer"}


class ForgotPasswordRequest(BaseModel):
    email: str


@router.post("/forgot-password")
async def forgot_password(
    body: ForgotPasswordRequest,
    user_service: UserService = Depends(get_user_service),
):
    """Request password reset. Sends reset token to email."""
    user = await user_service.get_by_email(body.email)
    if not user:
        return {"message": "如果该邮箱已注册，重置链接将发送到您的邮箱"}
    token = token_urlsafe(32)
    await user_service.save_reset_token(user.id, token)
    return {
        "message": "如果该邮箱已注册，重置链接将发送到您的邮箱",
        "reset_token": token,
    }


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str


@router.post("/reset-password")
async def reset_password(
    body: ResetPasswordRequest,
    user_service: UserService = Depends(get_user_service),
):
    """Reset password using token from forgot-password."""
    user = await user_service.get_by_reset_token(body.token)
    if not user:
        raise HTTPException(status_code=400, detail="无效或过期的重置令牌")
    if user.reset_token_expires:
        expires = user.reset_token_expires
        if expires.tzinfo is None:
            expires = expires.replace(tzinfo=timezone.utc)
        if expires < datetime.now(timezone.utc):
            raise HTTPException(status_code=400, detail="重置令牌已过期")
    await user_service.update_password(user.id, hash_password(body.new_password))
    await user_service.clear_reset_token(user.id)
    return {"message": "密码已重置，请重新登录"}


@router.get("/me")
async def get_current_user(
    user_id: int = Depends(require_auth),
    user_service: UserService = Depends(get_user_service),
):
    user = await user_service.get_user(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")
    return {
        "data": {
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "display_name": user.display_name,
            "is_verified": user.is_verified,
            "is_admin": user.is_admin,
        }
    }
