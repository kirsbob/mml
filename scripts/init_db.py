#!/usr/bin/env python3
"""Database initialization script."""

from __future__ import annotations

import asyncio

from src.core.config import settings
from src.core.logging import setup_logging


async def init_database() -> None:
    setup_logging()
    from sqlalchemy.ext.asyncio import create_async_engine

    engine = create_async_engine(settings.database_url, echo=True)
    async with engine.begin() as conn:
        from src.models.base import Base
        await conn.run_sync(Base.metadata.create_all)
    await engine.dispose()
    print("Database initialized successfully.")


if __name__ == "__main__":
    asyncio.run(init_database())
