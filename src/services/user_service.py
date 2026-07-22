from __future__ import annotations

from src.repository.user_repository import UserRepository


class UserService:
    def __init__(self, user_repo: UserRepository) -> None:
        self._user_repo = user_repo

    async def get_user(self, user_id: int):
        return await self._user_repo.get(user_id)

    async def get_by_username(self, username: str):
        return await self._user_repo.get_by_username(username)

    async def get_by_email(self, email: str):
        return await self._user_repo.get_by_email(email)

    async def get_by_reset_token(self, token: str):
        return await self._user_repo.get_by_reset_token(token)

    async def create_user(self, user):
        return await self._user_repo.add(user)

    async def update_user(self, user):
        return await self._user_repo.update(user)

    async def update_last_login(self, user_id: int) -> None:
        await self._user_repo.update_last_login(user_id)

    async def update_password(self, user_id: int, hashed_password: str) -> None:
        await self._user_repo.update_password(user_id, hashed_password)

    async def save_reset_token(self, user_id: int, token: str) -> None:
        await self._user_repo.save_reset_token(user_id, token)

    async def clear_reset_token(self, user_id: int) -> None:
        await self._user_repo.clear_reset_token(user_id)
