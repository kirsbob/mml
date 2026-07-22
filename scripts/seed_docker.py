#!/usr/bin/env python3
"""
Seed minimal data for Docker pipeline verification.

Creates: user, 5 funds with 30-day NAV history, simulated account + positions.
Usage: python scripts/seed_docker.py
"""

from __future__ import annotations

import asyncio
import random
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from src.core.config import settings
from src.models.advice import AIAdvice, RebalanceAdvice
from src.models.analysis import FundAnalysis, MacroAnalysis, MarketAnalysis
from src.models.announcement import Announcement
from src.models.base import Base
from src.models.fund import Fund, FundStatus, FundType
from src.models.holding import Holding, HoldingHistory
from src.models.log import SystemLog
from src.models.market import MarketIndex, MarketIndexHistory
from src.models.nav import NavHistory
from src.models.news import News, NewsAnalysis
from src.models.portfolio import Portfolio, PortfolioFund
from src.models.report import Report
from src.models.risk import RiskAlert, RiskRule
from src.models.user import User
from src.trading.models import SimulatedAccount, SimulatedOrder, SimulatedPosition


async def seed(db_url: str) -> None:
    engine = create_async_engine(db_url)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    fac = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with fac() as sess:
        existing = await sess.execute(select(User).limit(1))
        if existing.scalar_one_or_none():
            print("[SKIP] Database already seeded, clearing first...")
            for model in [
                RiskAlert, RiskRule, RebalanceAdvice, AIAdvice, NewsAnalysis,
                FundAnalysis, MacroAnalysis, MarketAnalysis,
                SystemLog, Report, Announcement, News,
                SimulatedOrder, SimulatedPosition, SimulatedAccount,
                PortfolioFund, HoldingHistory, Holding, Portfolio,
                NavHistory, MarketIndexHistory, MarketIndex, Fund, User,
            ]:
                await sess.execute(model.__table__.delete())
            await sess.commit()
            print("[OK]   Cleared all tables")

        # 1) Create user
        from src.core.security import hash_password
        u = User(
            username="demo",
            email="demo@fundpilot.ai",
            hashed_password=hash_password("demo123"),
            display_name="Demo用户",
        )
        sess.add(u)
        await sess.flush()
        print(f"[OK]   Created user id={u.id} (demo / demo123)")

        # 2) Create 5 funds
        fund_specs = [
            ("110011", "易方达中小盘混合", FundType.MIXED, "易方达基金", "张坤"),
            ("005827", "易方达蓝筹精选混合", FundType.MIXED, "易方达基金", "张坤"),
            ("161725", "招商中证白酒指数", FundType.INDEX, "招商基金", "侯昊"),
            ("003095", "中欧医疗健康混合A", FundType.MIXED, "中欧基金", "葛兰"),
            ("519300", "沪深300ETF联接A", FundType.INDEX, "大成基金", "杨宇"),
        ]
        funds = []
        for code, name, ftype, comp, mgr in fund_specs:
            f = Fund(
                code=code, name=name, fund_type=ftype, status=FundStatus.ACTIVE,
                company=comp, manager=mgr,
                inception_date=date(2018, 1, 1),
                fund_scale=Decimal("5000000000"),
                benchmark="沪深300指数收益率×80%+中债总指数收益率×20%",
            )
            sess.add(f)
            funds.append(f)
        await sess.flush()
        print(f"[OK]   Created {len(funds)} funds")

        # 3) Create 30-day NAV history for each fund
        random.seed(42)
        for f in funds:
            nav = Decimal(str(round(random.uniform(1.0, 5.0), 4)))
            for i in range(30):
                d = date.today() - timedelta(days=29 - i)
                change = Decimal(str(round(random.uniform(-0.03, 0.04), 4)))
                nav += change
                if nav < Decimal("0.3"):
                    nav = Decimal("0.3")
                sess.add(NavHistory(
                    fund_id=f.id, nav_date=d,
                    unit_nav=nav, accum_nav=nav,
                    daily_return=change / (nav - change) if nav != change else Decimal("0"),
                ))
        await sess.flush()
        print(f"[OK]   Created 30-day NAV history for each fund")

        # 4) Create simulated account with 100k cash
        acc = SimulatedAccount(
            user_id=u.id, initial_capital=Decimal("100000"),
            cash_balance=Decimal("100000"), total_value=Decimal("100000"),
        )
        sess.add(acc)
        await sess.flush()
        print(f"[OK]   Created simulated account (initial: 100,000)")

        # 5) Buy each fund (¥20,000 each, total ¥100,000)
        for f in funds:
            nav_result = await sess.execute(
                select(NavHistory)
                .where(NavHistory.fund_id == f.id)
                .order_by(NavHistory.nav_date.desc())
                .limit(1)
            )
            latest_nav = nav_result.scalar_one_or_none()
            price = latest_nav.unit_nav if latest_nav else Decimal("1.0")
            shares = Decimal("20000") / price

            pos = SimulatedPosition(
                user_id=u.id, fund_id=f.id,
                shares=shares, avg_cost=price,
                total_cost=Decimal("20000"),
            )
            sess.add(pos)

            order = SimulatedOrder(
                user_id=u.id, fund_id=f.id,
                order_type="market", direction="buy",
                requested_shares=shares, filled_shares=shares,
                price=price, status="filled",
                total_amount=Decimal("20000"),
            )
            sess.add(order)

        # Update account to 0 cash after buying
        acc.cash_balance = Decimal("0")
        acc.total_value = Decimal("100000")

        await sess.commit()
        print(f"[OK]   Created 5 positions (20,000 each, 0 cash)")
        print(f"\n[DONE] Seed complete. Ready for pipeline verification.")

    await engine.dispose()


if __name__ == "__main__":
    db = settings.database_url
    print(f"Seeding database: {db}")
    asyncio.run(seed(db))
