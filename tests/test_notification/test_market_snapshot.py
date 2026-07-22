from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.market import MarketIndex, MarketIndexHistory
from src.repository.market_repository import MarketIndexHistoryRepository, MarketIndexRepository
from src.notification.templates import render_daily_email


@pytest.mark.asyncio
async def test_market_snapshot_renders_in_email(db_session: AsyncSession) -> None:
    """验证市场指数数据在邮件模板中正确渲染。"""
    idx_repo = MarketIndexRepository(db_session)
    hist_repo = MarketIndexHistoryRepository(db_session)

    idx = MarketIndex(code="000001", name="上证指数", exchange="SSE", category="index")
    await idx_repo.add(idx)

    hist = MarketIndexHistory(
        index_id=idx.id, trade_date=date.today(),
        close_price=Decimal("3200.50"), change_pct=Decimal("0.0125"),
    )
    await hist_repo.add(hist)

    snapshot = [{"code": "000001", "name": "上证指数", "close": 3200.50, "change_pct": 0.0125}]
    md = {"indices": snapshot, "market_breadth": {"上涨": 1500, "下跌": 3000}, "sentiment_score": 45.0}
    html, text = render_daily_email(
        portfolio_name="测试组合",
        summary={"total_value": 10000, "total_return": 500, "return_pct": 5.0, "position_count": 2},
        positions=[],
        suggestions=[],
        optimization={},
        alerts=[],
        ai_summary="测试",
        period_label="每日复盘",
        market_snapshot=snapshot,
        market_data=md,
    )
    assert "上证指数" in html
    assert "1.25%" in html or "▲" in html


@pytest.mark.asyncio
async def test_market_snapshot_empty_not_in_email() -> None:
    """空快照不显示市场指数表格。"""
    html, text = render_daily_email(
        portfolio_name="测试组合",
        summary={"total_value": 10000, "total_return": 0, "return_pct": 0, "position_count": 0},
        positions=[],
        suggestions=[],
        optimization={},
        alerts=[],
        ai_summary="",
        market_snapshot=None,
    )
    assert "市场指数" not in html
