from __future__ import annotations

import dataclasses
import logging
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

from src.analysis.base import AnalysisPeriod
from src.models.fund import Fund
from src.repository.fund_repository import FundRepository
from src.repository.nav_repository import NavHistoryRepository

logger = logging.getLogger(__name__)


@dataclass
class BacktestResult:
    total_return: float = 0.0
    annualized_return: float = 0.0
    volatility: float = 0.0
    sharpe: float = 0.0
    max_drawdown: float = 0.0
    max_drawdown_pct: float = 0.0
    win_rate: float = 0.0
    profit_factor: float = 0.0
    total_trades: int = 0
    final_value: float = 0.0
    initial_value: float = 0.0
    daily_returns: list[float] = dataclasses.field(default_factory=list)
    equity_curve: list[float] = dataclasses.field(default_factory=list)
    trades: list[dict[str, Any]] = dataclasses.field(default_factory=list)


class BacktestEngine:
    """Simple backtesting engine for portfolio rebalancing simulation."""

    RISK_FREE_RATE = 0.02

    def __init__(
        self,
        nav_repo: NavHistoryRepository,
        fund_repo: FundRepository,
    ) -> None:
        self._nav_repo = nav_repo
        self._fund_repo = fund_repo

    async def run(
        self,
        fund_ids: list[int],
        weights: list[Decimal],
        initial_capital: Decimal = Decimal("100000"),
        start_date: date | None = None,
        end_date: date | None = None,
        rebalance_freq_days: int = 90,
    ) -> BacktestResult:
        if len(fund_ids) != len(weights):
            raise ValueError("fund_ids and weights must have same length")

        end = end_date or date.today()
        start = start_date or (end - timedelta(days=365))

        nav_data: dict[int, list[Any]] = {}
        for fid in fund_ids:
            navs = await self._nav_repo.list_by_date_range(fid, start, end)
            nav_data[fid] = sorted(navs, key=lambda n: n.nav_date)

        if not nav_data:
            return BacktestResult()

        common_dates = None
        for navs in nav_data.values():
            dates = {n.nav_date for n in navs}
            common_dates = dates if common_dates is None else common_dates & dates
        if not common_dates:
            return BacktestResult()

        sorted_dates = sorted(common_dates)
        if len(sorted_dates) < 2:
            return BacktestResult()

        cash = float(initial_capital)
        shares: dict[int, float] = {}
        equity_curve: list[float] = [float(initial_capital)]
        trades: list[dict[str, Any]] = []

        total_weight = sum(float(w) for w in weights)
        if total_weight == 0:
            return BacktestResult()

        for i, d in enumerate(sorted_dates):
            nav_vals: dict[int, float] = {}
            for fid in fund_ids:
                nav = next((n for n in nav_data[fid] if n.nav_date == d), None)
                if nav is not None:
                    nav_vals[fid] = float(nav.unit_nav)

            is_rebalance = i == 0 or (i % rebalance_freq_days == 0)

            if is_rebalance and nav_vals:
                target_values = [float(initial_capital) * (float(w) / total_weight) for w in weights]
                for j, fid in enumerate(fund_ids):
                    if fid in nav_vals and nav_vals[fid] > 0:
                        new_shares = target_values[j] / nav_vals[fid]
                        old_shares = shares.get(fid, 0)
                        diff = new_shares - old_shares
                        if abs(diff) > 0.01:
                            trades.append({
                                "date": d.isoformat(),
                                "fund_id": fid,
                                "action": "buy" if diff > 0 else "sell",
                                "shares": round(abs(diff), 4),
                                "price": round(nav_vals[fid], 4),
                                "amount": round(abs(diff) * nav_vals[fid], 2),
                            })
                        shares[fid] = new_shares

            total_value = cash
            for fid in fund_ids:
                if fid in nav_vals:
                    total_value += shares.get(fid, 0) * nav_vals[fid]
            equity_curve.append(total_value)

        if len(equity_curve) < 2:
            return BacktestResult()

        daily_rets = []
        for k in range(1, len(equity_curve)):
            prev = equity_curve[k - 1]
            if prev > 0:
                daily_rets.append((equity_curve[k] - prev) / prev)
            else:
                daily_rets.append(0.0)

        total_ret = (equity_curve[-1] - float(initial_capital)) / float(initial_capital)
        n = len(daily_rets)
        avg_ret = sum(daily_rets) / n if n > 0 else 0.0
        annual_ret = (1 + avg_ret) ** 252 - 1 if avg_ret > -1 else -1.0
        variance = sum((r - avg_ret) ** 2 for r in daily_rets) / n if n > 0 else 0.0
        vol = (variance * 252) ** 0.5 if variance > 0 else 0.0
        sharpe = (annual_ret - self.RISK_FREE_RATE) / vol if vol > 0 else 0.0

        peak = equity_curve[0]
        max_dd_val = 0.0
        max_dd_pct = 0.0
        for v in equity_curve:
            if v > peak:
                peak = v
            dd = peak - v
            dd_pct = dd / peak if peak > 0 else 0
            if dd > max_dd_val:
                max_dd_val = dd
                max_dd_pct = dd_pct

        wins = [r for r in daily_rets if r > 0]
        losses = [r for r in daily_rets if r < 0]
        win_rate = len(wins) / len(daily_rets) if daily_rets else 0.0
        profit_factor = sum(wins) / abs(sum(losses)) if losses and sum(losses) != 0 else float("inf") if wins else 0.0

        return BacktestResult(
            total_return=round(total_ret, 4),
            annualized_return=round(annual_ret, 4),
            volatility=round(vol, 4),
            sharpe=round(sharpe, 4),
            max_drawdown=round(max_dd_val, 4),
            max_drawdown_pct=round(max_dd_pct, 4),
            win_rate=round(win_rate, 4),
            profit_factor=round(profit_factor, 4),
            total_trades=len(trades),
            final_value=round(equity_curve[-1], 2),
            initial_value=float(initial_capital),
            daily_returns=[round(r, 6) for r in daily_rets],
            equity_curve=[round(v, 2) for v in equity_curve],
            trades=trades,
        )

    async def compare_strategies(
        self,
        fund_ids: list[int],
        initial_capital: Decimal = Decimal("100000"),
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> dict[str, BacktestResult]:
        """Compare multiple strategies: equal-weight, momentum, minimum-variance."""
        n = len(fund_ids)
        strategies: dict[str, list[Decimal]] = {}

        # Equal weight
        eq_w = Decimal("1.0") / Decimal(str(n))
        strategies["equal_weight"] = [eq_w] * n

        # Risk parity (inverse volatility weight)
        if n > 1:
            from collections import defaultdict
            vols: dict[int, float] = {}
            for fid in fund_ids:
                navs = await self._nav_repo.list_by_date_range(fid, start_date or (end_date or date.today()) - timedelta(days=90), end_date or date.today())
                if len(navs) >= 2:
                    sorted_navs = sorted(navs, key=lambda x: x.nav_date)
                    rets = []
                    for i in range(1, len(sorted_navs)):
                        if sorted_navs[i-1].unit_nav and sorted_navs[i-1].unit_nav > 0:
                            rets.append(float(sorted_navs[i].unit_nav) / float(sorted_navs[i-1].unit_nav) - 1)
                    if rets:
                        vols[fid] = (sum((r - sum(rets)/len(rets))**2 for r in rets) / len(rets)) ** 0.5

            if vols:
                inv_vols = {fid: 1.0 / max(v, 1e-6) for fid, v in vols.items()}
                total_inv = sum(inv_vols.values())
                strategies["risk_parity"] = [Decimal(str(inv_vols.get(fid, 1.0/n) / total_inv)) for fid in fund_ids]

        results: dict[str, BacktestResult] = {}
        for name, weights in strategies.items():
            if sum(float(w) for w in weights) < 0.001:
                continue
            results[name] = await self.run(fund_ids, weights, initial_capital, start_date, end_date)

        return results
