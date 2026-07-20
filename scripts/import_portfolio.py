import asyncio
import json
from datetime import date, timedelta
from decimal import Decimal
import random

from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from src.models.base import Base
from src.models.fund import Fund, FundStatus, FundType
from src.models.nav import NavHistory
from src.models.portfolio import Portfolio, PortfolioFund
from src.models.user import User
from src.trading.models import SimulatedAccount, SimulatedPosition, SimulatedOrder

DB = "sqlite+aiosqlite:///C:/Users/Wu/fundpilot-ai/fundpilot.db"

# User's real portfolio
PORTFOLIO = [
    {"code": "000043", "name": "嘉实美国成长股票(QDII)", "fund_type": "QDII", "company": "嘉实基金",
     "value": 1320.84, "daily_rtn": -13.64, "daily_pct": -1.02, "total_rtn": 12.64, "total_pct": 0.97, "sector": "美国成长"},
    {"code": "011036", "name": "嘉实中证稀土产业ETF联接C", "fund_type": "INDEX", "company": "嘉实基金",
     "value": 751.68, "daily_rtn": None, "daily_pct": None, "total_rtn": -148.34, "total_pct": -16.48, "sector": "稀土产业"},
    {"code": "025660", "name": "招商中国机遇股票C", "fund_type": "STOCK", "company": "招商基金",
     "value": 289.25, "daily_rtn": None, "daily_pct": None, "total_rtn": -110.75, "total_pct": -27.69, "sector": "CPO"},
    {"code": "026562", "name": "国泰海通制造升级睿选混合C", "fund_type": "MIXED", "company": "国泰海通",
     "value": 496.41, "daily_rtn": None, "daily_pct": None, "total_rtn": -103.27, "total_pct": -17.22, "sector": "可控核聚变"},
    {"code": "007827", "name": "华润元大量化优选C", "fund_type": "MIXED", "company": "华润元大",
     "value": 399.86, "daily_rtn": None, "daily_pct": None, "total_rtn": -100.14, "total_pct": -20.03, "sector": None},
    {"code": "008987", "name": "广发上海金ETF联接C", "fund_type": "INDEX", "company": "广发基金",
     "value": 1372.00, "daily_rtn": None, "daily_pct": None, "total_rtn": -157.26, "total_pct": -10.28, "sector": "上海金"},
    {"code": "019670", "name": "广发港股创新药ETF联接(QDII)A", "fund_type": "QDII", "company": "广发基金",
     "value": 2780.86, "daily_rtn": None, "daily_pct": None, "total_rtn": -315.23, "total_pct": -10.18, "sector": "香港创新药"},
    {"code": "012768", "name": "华夏中证动漫游戏ETF联接A", "fund_type": "INDEX", "company": "华夏基金",
     "value": 2102.69, "daily_rtn": None, "daily_pct": None, "total_rtn": -344.17, "total_pct": -14.07, "sector": "中证动漫游戏"},
]


async def import_portfolio():
    engine = create_async_engine(DB)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    fac = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async with fac() as sess:
        # Clear old trading/portfolio data
        for tbl in [SimulatedPosition, SimulatedOrder, SimulatedAccount, PortfolioFund, Portfolio, NavHistory, Fund]:
            await sess.execute(delete(tbl))
        await sess.commit()

        # Create demo user
        u = User(username="demo", email="demo@fundpilot.ai", hashed_password="demo")
        sess.add(u)
        await sess.flush()

        # Insert funds
        fund_map = {}
        for p in PORTFOLIO:
            f = Fund(
                code=p["code"], name=p["name"],
                fund_type=getattr(FundType, p["fund_type"]),
                status=FundStatus.ACTIVE,
                company=p["company"],
            )
            sess.add(f)
            await sess.flush()
            fund_map[p["code"]] = f

        # Generate NAV history (30 days, seeded random around cost price)
        random.seed(42)
        for p in PORTFOLIO:
            f = fund_map[p["code"]]
            cost = p["value"] / (1 + p["total_pct"] / 100) if p["total_pct"] else p["value"]
            base_nav = Decimal(str(round(cost / 100, 4)))  # normalize to ~1-5 range
            nav = base_nav
            for i in range(30):
                d = date.today() - timedelta(days=29 - i)
                nav += Decimal(str(round(random.uniform(-0.03, 0.03), 4)))
                if nav < Decimal("0.1"):
                    nav = Decimal("0.1")
                sess.add(NavHistory(fund_id=f.id, nav_date=d, unit_nav=nav, accum_nav=nav))

        # Create portfolio
        pfolio = Portfolio(name="我的组合", user_id=u.id, is_active=True)
        sess.add(pfolio)
        await sess.flush()

        total_value = sum(p["value"] for p in PORTFOLIO)  # ~9513.59
        for p in PORTFOLIO:
            tgt = round(p["value"] / total_value, 4)
            sess.add(PortfolioFund(
                portfolio_id=pfolio.id, fund_id=fund_map[p["code"]].id,
                target_pct=Decimal(str(tgt)),
                lower_bound=Decimal("0.03"),
                upper_bound=Decimal("0.30"),
            ))

        # Create simulated account
        cash = Decimal("10000")
        initial = Decimal(str(round(total_value + float(cash), 2)))
        acc = SimulatedAccount(
            user_id=u.id, initial_capital=initial, cash_balance=cash,
            total_value=Decimal(str(round(total_value + float(cash), 2))),
        )
        sess.add(acc)
        await sess.flush()

        # Create positions matching user's real data
        for p in PORTFOLIO:
            f = fund_map[p["code"]]
            cost = Decimal(str(round(p["value"] / (1 + p["total_pct"] / 100) if p["total_pct"] else p["value"], 2)))
            shares = Decimal(str(round(p["value"] / 2, 2)))
            avg_cost_val = cost / Decimal(str(float(shares))) if shares else Decimal("1")
            pos = SimulatedPosition(
                user_id=u.id, fund_id=f.id,
                shares=shares,
                avg_cost=Decimal(str(round(avg_cost_val, 4))),
                total_cost=cost,
                total_return=Decimal(str(round(p["total_rtn"], 2))),
                return_pct=Decimal(str(round(p["total_pct"], 2))) / Decimal("100"),
            )
            sess.add(pos)

        await sess.commit()
        print(f"Imported {len(PORTFOLIO)} funds, portfolio, account (total CNY {total_value:.2f})")


if __name__ == "__main__":
    asyncio.run(import_portfolio())
