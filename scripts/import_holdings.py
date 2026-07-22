#!/usr/bin/env python3
"""
Import user's real holdings with actual fund codes.
Usage: python scripts/import_holdings.py
"""

from __future__ import annotations

import asyncio
import logging
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from src.core.config import settings
from src.models.base import Base
from src.models.fund import Fund, FundStatus, FundType
from src.models.nav import NavHistory
from src.trading.models import SimulatedAccount, SimulatedOrder, SimulatedPosition

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# User's actual holdings
HOLDINGS = [
    {"code": "000043", "name": "嘉实美国成长股票", "type": FundType.STOCK, "sector": "美国成长",
     "value": 1368.26, "cost": 1328.20, "shares": 489.15, "note": "定投"},
    {"code": "011036", "name": "嘉实中证稀土产业", "type": FundType.INDEX, "sector": "稀土产业",
     "value": 767.09, "cost": 900.02, "shares": 592.36, "note": ""},
    {"code": "025660", "name": "招商中国机遇股票C", "type": FundType.STOCK, "sector": "CPO",
     "value": 308.93, "cost": 400.00, "shares": 245.18, "note": ""},
    {"code": "026563", "name": "国泰海通制造升级", "type": FundType.MIXED, "sector": "可控核聚变",
     "value": 489.79, "cost": 599.69, "shares": 396.28, "note": ""},
    {"code": "007827", "name": "华润元大量化优选", "type": FundType.MIXED, "sector": "量化",
     "value": 412.29, "cost": 500.00, "shares": 334.56, "note": ""},
    {"code": "008987", "name": "广发上海金ETF联接C", "type": FundType.INDEX, "sector": "上海金",
     "value": 1397.45, "cost": 1529.26, "shares": 1123.67, "note": ""},
    {"code": "019671", "name": "广发港股创新药ETF", "type": FundType.INDEX, "sector": "香港创新药",
     "value": 2890.53, "cost": 3105.10, "shares": 4612.89, "note": ""},
    {"code": "012789", "name": "华夏中证动漫游戏", "type": FundType.INDEX, "sector": "中证动漫游戏",
     "value": 2161.56, "cost": 2446.87, "shares": 1789.34, "note": ""},
]

TOTAL_VALUE = sum(h["value"] for h in HOLDINGS)  # ~9795.88
TOTAL_COST = sum(h["cost"] for h in HOLDINGS)


async def import_holdings(db_url: str) -> None:
    engine = create_async_engine(db_url)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    fac = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with fac() as sess:
        # Clear old data
        for model in [SimulatedOrder, SimulatedPosition, SimulatedAccount, NavHistory, Fund]:
            await sess.execute(model.__table__.delete())
        await sess.commit()
        logger.info("Cleared old data")

        # Create user
        from src.core.security import hash_password
        from src.models.user import User

        existing_user = await sess.execute(select(User).where(User.username == "demo"))
        user = existing_user.scalar_one_or_none()
        if not user:
            user = User(
                username="demo", email="demo@fundpilot.ai",
                hashed_password=hash_password("demo123"), display_name="Demo用户",
            )
            sess.add(user)
            await sess.flush()
        uid = user.id

        # Create funds
        funds = []
        for h in HOLDINGS:
            f = Fund(
                code=h["code"], name=h["name"], fund_type=h["type"],
                status=FundStatus.ACTIVE,
            )
            sess.add(f)
            funds.append(f)
        await sess.flush()
        logger.info("Created %d funds", len(funds))

        # Fetch real NAV data
        import importlib
        ak = importlib.import_module("akshare")

        for f, h in zip(funds, HOLDINGS):
            try:
                df = await asyncio.to_thread(
                    ak.fund_open_fund_info_em, symbol=f.code, indicator="单位净值走势"
                )
                if df is not None and not df.empty:
                    count = 0
                    for _, row in df.iterrows():
                        nav_date_str = str(row.get("净值日期", ""))
                        unit_nav = row.get("单位净值")
                        daily_return = row.get("日增长率")
                        if nav_date_str and unit_nav:
                            try:
                                nav_date = date.fromisoformat(nav_date_str)
                                sess.add(NavHistory(
                                    fund_id=f.id, nav_date=nav_date,
                                    unit_nav=Decimal(str(unit_nav)),
                                    daily_return=Decimal(str(daily_return)) if daily_return else None,
                                ))
                                count += 1
                            except (ValueError, TypeError):
                                continue
                    logger.info("  %s: %d NAV records", f.code, count)
            except Exception as e:
                logger.warning("  %s: NAV fetch failed - %s", f.code, e)

        await sess.flush()

        # Create simulated account
        initial_cap = Decimal(str(round(TOTAL_COST + 200, 2)))  # total cost + small cash buffer
        cash = Decimal(str(round(TOTAL_COST - sum(h["value"] for h in HOLDINGS), 2)))
        acc = SimulatedAccount(
            user_id=uid, initial_capital=initial_cap,
            cash_balance=max(cash, Decimal("0")),
            total_value=Decimal(str(TOTAL_VALUE)),
            total_return=Decimal(str(round(TOTAL_VALUE - float(initial_cap), 2))),
            return_pct=Decimal(str(round((TOTAL_VALUE / float(initial_cap) - 1) * 100, 4))),
        )
        sess.add(acc)
        await sess.flush()

        # Create positions
        for f, h in zip(funds, HOLDINGS):
            nav_result = await sess.execute(
                select(NavHistory).where(NavHistory.fund_id == f.id)
                .order_by(NavHistory.nav_date.desc()).limit(1)
            )
            latest = nav_result.scalar_one_or_none()
            price = latest.unit_nav if latest else Decimal(str(h.get("current_nav", 1.0)))

            shares = Decimal(str(round(h["shares"], 2)))
            cost_each = Decimal(str(h["cost"])) / shares if shares > 0 else Decimal("1.0")

            pos = SimulatedPosition(
                user_id=uid, fund_id=f.id,
                shares=shares, avg_cost=cost_each,
                total_cost=Decimal(str(h["cost"])),
            )
            sess.add(pos)

            order = SimulatedOrder(
                user_id=uid, fund_id=f.id,
                order_type="market", direction="buy",
                requested_shares=shares, filled_shares=shares,
                price=price, status="filled",
                total_amount=Decimal(str(h["cost"])),
            )
            sess.add(order)

        await sess.commit()
        logger.info("Done. 8 funds, NAV data, positions imported.")

    await engine.dispose()


if __name__ == "__main__":
    db = settings.database_url
    logger.info("Importing to: %s", db)
    asyncio.run(import_holdings(db))
