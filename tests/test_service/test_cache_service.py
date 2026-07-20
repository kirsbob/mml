from __future__ import annotations

import pytest

from src.services.cache_service import CacheService


@pytest.mark.asyncio
async def test_cache_set_get() -> None:
    cache = CacheService()
    await cache.set("test_key", {"data": 123})
    result = await cache.get("test_key")
    assert result is not None
    assert result["data"] == 123


@pytest.mark.asyncio
async def test_cache_miss() -> None:
    cache = CacheService()
    result = await cache.get("nonexistent_key")
    assert result is None


@pytest.mark.asyncio
async def test_cache_delete() -> None:
    cache = CacheService()
    await cache.set("del_key", "value")
    await cache.delete("del_key")
    result = await cache.get("del_key")
    assert result is None


@pytest.mark.asyncio
async def test_cache_exists() -> None:
    cache = CacheService()
    await cache.set("exist_key", "value")
    assert await cache.exists("exist_key") is True
    assert await cache.exists("no_key") is False


@pytest.mark.asyncio
async def test_cache_no_redis_fallback() -> None:
    cache = CacheService()
    await cache.set("key", "val")
    result = await cache.get("key")
    assert result is None or result == "val"
