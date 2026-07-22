from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from src.api.v1.router import v1_router
from src.core.config import settings
from src.core.container import container
from src.core.logging import setup_logging
from src.core.rate_limit import RateLimitMiddleware
from src.models.__all_models import *  # noqa: F401, F403
from src.models.base import Base
from src.scheduler.tasks import shutdown_scheduler, start_scheduler


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging()
    engine = await container.get_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    bus = container.get_message_bus()
    scheduler_started = start_scheduler()
    yield
    try:
        if scheduler_started:
            shutdown_scheduler()
    finally:
        if bus is not None:
            await bus.clear()
        await container.close()
        await engine.dispose()


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

RateLimitMiddleware.install(app, max_requests=100, window_seconds=60)

app.include_router(v1_router)

import os
static_dir = os.path.join(os.path.dirname(__file__), "api", "v1", "static")
app.mount("/static", StaticFiles(directory=static_dir), name="static")


@app.get("/")
async def root():
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "docs": "/docs",
    }
