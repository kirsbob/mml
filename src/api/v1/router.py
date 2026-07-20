from fastapi import APIRouter

from src.api.v1.endpoints import (
    advice,
    analysis,
    auth,
    broker,
    dashboard,
    funds,
    learning,
    portfolio,
    reports,
    risk,
    system,
    trading,
)

v1_router = APIRouter(prefix="/api/v1")

v1_router.include_router(auth.router)
v1_router.include_router(funds.router)
v1_router.include_router(portfolio.router)
v1_router.include_router(analysis.router)
v1_router.include_router(advice.router)
v1_router.include_router(reports.router)
v1_router.include_router(risk.router)
v1_router.include_router(trading.router)
v1_router.include_router(broker.router)
v1_router.include_router(learning.router)
v1_router.include_router(dashboard.router)
v1_router.include_router(system.router)
