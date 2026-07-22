"""Simple in-memory rate limiter middleware."""

from __future__ import annotations

import time
from collections import defaultdict
from typing import Callable

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Per-IP rate limiter using sliding window.

    Limits requests per IP per window. Default: 60 requests per 60 seconds.
    """

    def __init__(
        self,
        app,
        max_requests: int = 60,
        window_seconds: int = 60,
        exclude_paths: list[str] | None = None,
    ) -> None:
        super().__init__(app)
        self._max_requests = max_requests
        self._window = window_seconds
        self._requests: dict[str, list[float]] = defaultdict(list)
        self._exclude = set(exclude_paths or ["/docs", "/redoc", "/openapi.json", "/static/", "/api/v1/system/health"])

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        path = request.url.path
        for prefix in self._exclude:
            if path.startswith(prefix):
                return await call_next(request)

        ip = request.client.host if request.client else "unknown"
        now = time.time()
        cutoff = now - self._window

        self._requests[ip] = [t for t in self._requests[ip] if t > cutoff]

        if len(self._requests[ip]) >= self._max_requests:
            retry_after = int(self._window - (now - self._requests[ip][0]))
            return JSONResponse(
                status_code=429,
                content={
                    "detail": "Too many requests",
                    "retry_after_seconds": max(1, retry_after),
                },
                headers={"Retry-After": str(max(1, retry_after))},
            )

        self._requests[ip].append(now)
        return await call_next(request)

    @classmethod
    def install(cls, app, max_requests: int = 60, window_seconds: int = 60) -> None:
        app.add_middleware(
            cls,
            max_requests=max_requests,
            window_seconds=window_seconds,
        )
