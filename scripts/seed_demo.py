import asyncio
import json
import random
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from src.models.base import Base
from src.models.fund import Fund, FundStatus, FundType
from src.models.nav import NavHistory
from src.models.portfolio import Portfolio, PortfolioFund
from src.models.risk import RiskRule
from src.models.user import User

DB = "sqlite+aiosqlite:///C:/Users/Wu/fundpilot-ai/fundpilot.db"


async def seed():
    engine = create_async_engine(DB)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    fac = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with fac() as sess:
        r = await sess.execute(select(Fund).limit(1))
        if r.scalar_one_or_none():
            print("Already seeded")
            return

        u = User(username="demo", email="demo@fundpilot.ai", hashed_password="demo")
        sess.add(u)
        await sess.flush()

        funds_data = [
            ("110011", "易方达中小盘混合", "MIXED", "易方达基金"),
            ("005827", "易方达蓝筹精选混合", "MIXED", "易方达基金"),
            ("000001", "华夏成长混合", "MIXED", "华夏基金"),
            ("161725", "招商中证白酒指数", "INDEX", "招商基金"),
            ("003095", "中欧医疗健康混合A", "MIXED", "中欧基金"),
            ("260108", "景顺长城新兴成长混合", "MIXED", "景顺长城基金"),
            ("001938", "中欧时代先锋股票A", "STOCK", "中欧基金"),
            ("110022", "易方达消费行业股票", "STOCK", "易方达基金"),
            ("519300", "沪深300ETF联接A", "INDEX", "大成基金"),
            ("070032", "嘉实优化红利混合A", "MIXED", "嘉实基金"),
        ]
        funds = []
        for code, name, ftype, comp in funds_data:
            f = Fund(
                code=code, name=name,
                fund_type=getattr(FundType, ftype),
                status=FundStatus.ACTIVE,
                company=comp,
            )
            sess.add(f)
            funds.append(f)
        await sess.flush()

        random.seed(42)
        for f in funds:
            nav = Decimal(str(round(random.uniform(1.0, 5.0), 4)))
            for i in range(30):
                d = date.today() - timedelta(days=29 - i)
                nav += Decimal(str(round(random.uniform(-0.05, 0.05), 4)))
                if nav < Decimal("0.5"):
                    nav = Decimal("0.5")
                sess.add(NavHistory(fund_id=f.id, nav_date=d, unit_nav=nav, accum_nav=nav))
        await sess.flush()

        p = Portfolio(name="Demo组合", user_id=u.id, is_active=True)
        sess.add(p)
        await sess.flush()
        for i, f in enumerate(funds[:5]):
            sess.add(
                PortfolioFund(
                    portfolio_id=p.id, fund_id=f.id,
                    target_pct=Decimal(str(round(0.2 - i * 0.02, 4))),
                    lower_bound=Decimal("0.05"),
                    upper_bound=Decimal("0.35"),
                )
            )

        sess.add(RiskRule(name="最大回撤限制", rule_type="max_drawdown", params=json.dumps({"threshold": 0.2}), severity="error", user_id=None))
        sess.add(RiskRule(name="最小Sharpe", rule_type="min_sharpe", params=json.dumps({"threshold": 0.5}), severity="warning", user_id=None))

        await sess.commit()
        print(f"Seeded {len(funds)} funds, 1 portfolio, 2 risk rules")


if __name__ == "__main__":
    asyncio.run(seed())
