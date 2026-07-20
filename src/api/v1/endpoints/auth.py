from fastapi import APIRouter, Depends
from pydantic import BaseModel

from src.api.v1.dependencies import get_user_service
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


@router.post("/login")
async def login(
    body: LoginRequest,
    user_service: UserService = Depends(get_user_service),
):
    user = await user_service.get_by_username(body.username)
    if not user:
        return {"data": None, "error": "Invalid credentials"}
    return {"data": {"user_id": user.id, "username": user.username}}


@router.post("/register")
async def register(
    body: RegisterRequest,
    user_service: UserService = Depends(get_user_service),
):
    existing = await user_service.get_by_username(body.username)
    if existing:
        return {"data": None, "error": "Username already exists"}
    user = User(username=body.username, email=body.email, hashed_password=body.password)
    return {"data": await user_service.create_user(user)}


@router.post("/refresh")
async def refresh_token():
    return {"data": {"token": "mock-refreshed-token"}}
