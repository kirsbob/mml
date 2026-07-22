import asyncio
from decimal import Decimal
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from src.trading.models import SimulatedAccount, SimulatedPosition, SimulatedOrder
from src.models.nav import NavHistory
from src.models.fund import Fund

# Actual holding data from user
HOLDINGS = {
    "000043": {"value": 1368.26, "cost": 1328.20, "name": "嘉实美国成长股票"},
    "011036": {"value": 767.09,  "cost": 900.02,  "name": "嘉实中证稀土产业"},
    "025660": {"value": 308.93,  "cost": 400.00,  "name": "招商中国机遇股票C"},
    "026563": {"value": 489.79,  "cost": 599.69,  "name": "国泰海通制造升级"},
    "007827": {"value": 412.29,  "cost": 500.00,  "name": "华润元大量化优选"},
    "008987": {"value": 1397.45, "cost": 1529.26, "name": "广发上海金ETF联接C"},
    "019671": {"value": 2890.53, "cost": 3105.10, "name": "广发港股创新药ETF"},
    "012789": {"value": 2161.56, "cost": 2446.87, "name": "华夏中证动漫游戏"},
}

async def main():
    engine = create_async_engine("sqlite+aiosqlite:///C:/Users/Wu/fundpilot-ai/fundpilot.db")
    fac = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with fac() as sess:
        # Get all funds
        r = await sess.execute(select(Fund))
        funds = {f.code: f for f in r.scalars().all()}

        total_value = Decimal("0")
        total_cost = Decimal("0")

        for code, h in HOLDINGS.items():
            f = funds.get(code)
            if not f:
                print(f"Fund {code} not found!")
                continue

            # Get latest NAV
            r2 = await sess.execute(
                select(NavHistory).where(NavHistory.fund_id == f.id)
                .order_by(NavHistory.nav_date.desc()).limit(1)
            )
            nav = r2.scalar_one_or_none()
            if not nav or nav.unit_nav <= 0:
                print(f"  {code}: no NAV, skipping")
                continue

            price = nav.unit_nav
            value = Decimal(str(h["value"]))
            cost = Decimal(str(h["cost"]))

            shares = (value / price).quantize(Decimal("0.01"))
            if shares <= 0:
                shares = Decimal("1")

            avg_cost = cost / shares if shares > 0 else price

            # Update or create position
            r3 = await sess.execute(
                select(SimulatedPosition).where(
                    SimulatedPosition.fund_id == f.id
                )
            )
            pos = r3.scalar_one_or_none()
            if pos:
                pos.shares = shares
                pos.avg_cost = avg_cost
                pos.total_cost = cost
            else:
                pos = SimulatedPosition(
                    user_id=1, fund_id=f.id,
                    shares=shares, avg_cost=avg_cost, total_cost=cost,
                )
                sess.add(pos)

            total_value += value
            total_cost += cost

            recalc_value = shares * price
            recalc_return = recalc_value - cost
            recalc_pct = (recalc_return / cost * 100) if cost > 0 else Decimal("0")
            print(f"  {code} {h['name']}: shares={float(shares):.2f}, nav={float(price):.4f}, "
                  f"value={float(recalc_value):.2f}, cost={float(cost):.2f}, "
                  f"return={float(recalc_pct):.2f}%")

        # Fix account
        r4 = await sess.execute(select(SimulatedAccount).limit(1))
        acc = r4.scalars().first()
        if acc:
            total_return = total_value - total_cost
            return_pct = (total_return / total_cost * 100) if total_cost > 0 else Decimal("0")
            acc.initial_capital = total_cost
            acc.total_value = total_value
            acc.total_return = total_return
            acc.return_pct = return_pct
            acc.cash_balance = Decimal("0")
            print(f"\nAccount: initial={float(total_cost):.2f}, value={float(total_value):.2f}, "
                  f"return={float(return_pct):.2f}%")

        await sess.commit()
        print("Done.")
    await engine.dispose()

asyncio.run(main())
