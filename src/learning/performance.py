from __future__ import annotations

import math
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any


@dataclass
class PerformanceMetrics:
    total_return: float = 0.0
    annualized_return: float = 0.0
    volatility: float = 0.0
    sharpe_ratio: float = 0.0
    sortino_ratio: float = 0.0
    max_drawdown: float = 0.0
    max_drawdown_pct: float = 0.0
    win_rate: float = 0.0
    profit_factor: float = 0.0
    total_trades: int = 0
    winning_trades: int = 0
    losing_trades: int = 0
    avg_return: float = 0.0
    avg_win: float = 0.0
    avg_loss: float = 0.0


class PerformanceTracker:
    RISK_FREE_RATE = 0.02

    def compute_metrics(
        self,
        daily_returns: list[float],
        trade_returns: list[float] | None = None,
    ) -> PerformanceMetrics:
        if not daily_returns:
            return PerformanceMetrics()

        n = len(daily_returns)
        total_ret = sum(daily_returns)
        avg_ret = total_ret / n if n > 0 else 0.0
        annualized_ret = (1 + avg_ret) ** 252 - 1 if avg_ret > -1 else -1.0

        variance = sum((r - avg_ret) ** 2 for r in daily_returns) / n if n > 0 else 0.0
        vol = math.sqrt(variance * 252) if variance > 0 else 0.0
        sharpe = (annualized_ret - self.RISK_FREE_RATE) / vol if vol > 0 else 0.0

        downside_returns = [r for r in daily_returns if r < 0]
        downside_var = sum((r - avg_ret) ** 2 for r in downside_returns) / n if n > 0 else 0.0
        downside_vol = math.sqrt(downside_var * 252) if downside_var > 0 else 0.0
        sortino = (annualized_ret - self.RISK_FREE_RATE) / downside_vol if downside_vol > 0 else 0.0

        peak = daily_returns[0]
        max_dd = 0.0
        max_dd_pct = 0.0
        cumulative = 1.0
        for r in daily_returns:
            cumulative *= 1 + r
            if cumulative > peak:
                peak = cumulative
            dd = peak - cumulative
            dd_pct = dd / peak if peak > 0 else 0.0
            if dd > max_dd:
                max_dd = dd
                max_dd_pct = dd_pct

        metrics = PerformanceMetrics(
            total_return=total_ret,
            annualized_return=annualized_ret,
            volatility=vol,
            sharpe_ratio=sharpe,
            sortino_ratio=sortino,
            max_drawdown=max_dd,
            max_drawdown_pct=max_dd_pct,
        )

        if trade_returns:
            wins = [r for r in trade_returns if r > 0]
            losses = [r for r in trade_returns if r <= 0]
            metrics.total_trades = len(trade_returns)
            metrics.winning_trades = len(wins)
            metrics.losing_trades = len(losses)
            metrics.win_rate = len(wins) / len(trade_returns) if trade_returns else 0.0
            total_win = sum(wins) if wins else 0.0
            total_loss = abs(sum(losses)) if losses else 0.0
            metrics.profit_factor = total_win / total_loss if total_loss > 0 else float("inf")
            metrics.avg_return = sum(trade_returns) / len(trade_returns) if trade_returns else 0.0
            metrics.avg_win = total_win / len(wins) if wins else 0.0
            metrics.avg_loss = total_loss / len(losses) if losses else 0.0

        return metrics

    async def track_portfolio_snapshot(
        self,
        user_id: int,
        trading_engine: Any,
    ) -> dict[str, Any]:
        summary = await trading_engine.get_portfolio_summary(user_id)
        return {
            "user_id": user_id,
            "total_value": float(summary.total_value),
            "cash_balance": summary.account.get("cash_balance", 0),
            "total_return": summary.total_return,
            "return_pct": float(summary.return_pct),
            "position_count": summary.position_count,
        }

    async def compute_portfolio_daily_returns(
        self,
        trading_engine: Any,
        nav_repo: Any,
        user_id: int,
        days: int = 30,
    ) -> list[float]:
        """根据当前持仓和每只基金的历史净值，计算组合日收益率序列。"""
        positions = await trading_engine.get_positions(user_id)
        if not positions:
            return []

        # 拉取每只基金最近 days+5 条净值，按日期升序排列
        histories: dict[int, list[Any]] = {}
        for p in positions:
            navs = await nav_repo.list_by_fund(p["fund_id"], limit=days + 5)
            histories[p["fund_id"]] = sorted(navs, key=lambda n: n.nav_date)

        # 取所有基金共同的交易日
        common_dates = None
        for navs in histories.values():
            dates = {n.nav_date for n in navs}
            common_dates = dates if common_dates is None else common_dates & dates
        if not common_dates:
            return []

        sorted_dates = sorted(common_dates)

        # 按日计算组合总市值
        values: list[float] = []
        for d in sorted_dates:
            total = Decimal("0")
            valid = True
            for p in positions:
                nav = next((n for n in histories[p["fund_id"]] if n.nav_date == d), None)
                if nav is None:
                    valid = False
                    break
                total += Decimal(str(p["shares"])) * nav.unit_nav
            if valid:
                values.append(float(total))

        # 计算日收益率
        returns: list[float] = []
        for i in range(1, len(values)):
            prev = values[i - 1]
            if prev == 0:
                returns.append(0.0)
            else:
                returns.append((values[i] - prev) / prev)
        return returns

    def compute_optimal_threshold(
        self,
        volatility: float,
        base_threshold: float = 0.05,
    ) -> float:
        if volatility <= 0:
            return base_threshold
        scaled = base_threshold * (1 + math.log1p(volatility * 10))
        return max(0.02, min(0.15, scaled))
