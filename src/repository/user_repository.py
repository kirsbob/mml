from __future__ import annotations

from datetime import datetime

from sqlalchemy import select

from src.models.user import User
from src.repository.base import Repository


class UserRepository(Repository[User]):
    def _model(self) -> type[User]:
        return User

    async def get_by_username(self, username: str) -> User | None:
        result = await self._session.execute(select(User).where(User.username == username))
        return result.scalar_one_or_none()

    async def get_by_email(self, email: str) -> User | None:
        result = await self._session.execute(select(User).where(User.email == email))
        return result.scalar_one_or_none()

    async def get_by_reset_token(self, token: str) -> User | None:
        result = await self._session.execute(select(User).where(User.reset_token == token))
        return result.scalar_one_or_none()

    async def update_last_login(self, user_id: int) -> None:
        from datetime import datetime, timezone
        await self.update_fields(user_id, last_login=datetime.now(timezone.utc))

    async def update_password(self, user_id: int, hashed_password: str) -> None:
        await self.update_fields(user_id, hashed_password=hashed_password)

    async def save_reset_token(self, user_id: int, token: str) -> None:
        from datetime import datetime, timedelta, timezone
        await self.update_fields(
            user_id,
            reset_token=token,
            reset_token_expires=datetime.now(timezone.utc) + timedelta(hours=1),
        )

    async def clear_reset_token(self, user_id: int) -> None:
        await self.update_fields(user_id, reset_token=None, reset_token_expires=None)
