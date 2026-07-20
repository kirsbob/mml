from __future__ import annotations

import json
import time
from typing import Any

from src.core.config import settings

try:
    import redis.asyncio as aioredis

    _redis_available = True
except ImportError:
    _redis_available = False


class _MemoryCache:
    def __init__(self) -> None:
        self._data: dict[str, Any] = {}
        self._ttl: dict[str, float] = {}

    def get(self, key: str) -> Any | None:
        if key in self._ttl and time.time() > self._ttl[key]:
            self._data.pop(key, None)
            self._ttl.pop(key, None)
            return None
        return self._data.get(key)

    def set(self, key: str, value: Any, ttl: int | None = None) -> None:
        self._data[key] = value
        if ttl:
            self._ttl[key] = time.time() + ttl

    def delete(self, key: str) -> None:
        self._data.pop(key, None)
        self._ttl.pop(key, None)

    def exists(self, key: str) -> bool:
        return self.get(key) is not None

    def clear(self) -> None:
        self._data.clear()
        self._ttl.clear()


class CacheService:
    def __init__(self) -> None:
        self._client: Any = None
        self._memory = _MemoryCache()
        self._enabled = _redis_available

    async def _get_client(self) -> Any:
        if self._client is None and self._enabled:
            try:
                self._client = aioredis.from_url(
                    settings.redis_url,
                    decode_responses=True,
                )
                await self._client.ping()
            except Exception:
                self._enabled = False
                self._client = None
        return self._client

    async def get(self, key: str) -> Any | None:
        client = await self._get_client()
        if client is not None:
            try:
                value = await client.get(key)
                if value is None:
                    return None
                return json.loads(value)
            except Exception:
                pass
        return self._memory.get(key)

    async def set(self, key: str, value: Any, ttl: int | None = None) -> None:
        client = await self._get_client()
        if client is not None:
            try:
                serialized = json.dumps(value, default=str)
                await client.set(key, serialized, ex=ttl or settings.cache_ttl)
                return
            except Exception:
                pass
        self._memory.set(key, value, ttl or settings.cache_ttl)

    async def delete(self, key: str) -> None:
        client = await self._get_client()
        if client is not None:
            try:
                await client.delete(key)
            except Exception:
                pass
        self._memory.delete(key)

    async def exists(self, key: str) -> bool:
        client = await self._get_client()
        if client is not None:
            try:
                return bool(await client.exists(key))
            except Exception:
                pass
        return self._memory.exists(key)

    async def clear_pattern(self, pattern: str) -> None:
        client = await self._get_client()
        if client is not None:
            try:
                cursor = 0
                while True:
                    cursor, keys = await client.scan(cursor=cursor, match=pattern)
                    if keys:
                        await client.delete(*keys)
                    if cursor == 0:
                        break
            except Exception:
                pass
        self._memory.clear()

    async def close(self) -> None:
        if self._client:
            try:
                await self._client.close()
            except Exception:
                pass
            self._client = None

    @property
    def is_enabled(self) -> bool:
        return self._enabled
