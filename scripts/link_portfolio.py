import asyncio
from decimal import Decimal
from sqlalchemy import select
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from src.models.fund import Fund
from src.models.portfolio import Portfolio, PortfolioFund

async def main():
    engine = create_async_engine("sqlite+aiosqlite:///C:/Users/Wu/fundpilot-ai/fundpilot.db")
    fac = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with fac() as sess:
        # Create portfolio
        r = await sess.execute(select(Portfolio).limit(1))
        pf = r.scalars().first()
        if not pf:
            pf = Portfolio(name="我的持仓", user_id=1, is_active=True)
            sess.add(pf)
            await sess.flush()
            print(f"Created portfolio id={pf.id}")
        else:
            pf.name = "我的持仓"
            print(f"Using portfolio id={pf.id}")

        # Clear old portfolio funds
        from sqlalchemy import delete
        await sess.execute(delete(PortfolioFund).where(PortfolioFund.portfolio_id == pf.id))

        # Add all 8 funds
        r = await sess.execute(select(Fund))
        funds = r.scalars().all()
        fund_values = {
            "000043": 1368.26, "011036": 767.09, "025660": 308.93,
            "026563": 489.79, "007827": 412.29, "008987": 1397.45,
            "019671": 2890.53, "012789": 2161.56,
        }
        total = sum(fund_values.values())
        for f in funds:
            val = fund_values.get(f.code, 0)
            pct = Decimal(str(round(val / total, 4)))
            sess.add(PortfolioFund(
                portfolio_id=pf.id, fund_id=f.id,
                target_pct=pct, current_pct=pct,
                lower_bound=Decimal("0"), upper_bound=Decimal("1"),
                rebalance_priority=0,
            ))
            print(f"  {f.code} -> {float(pct)*100:.1f}%")

        await sess.commit()
        print("Done. 8 funds linked to portfolio.")

    await engine.dispose()

asyncio.run(main())
