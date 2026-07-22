from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from src.learning.optimizer import ParameterOptimizer
from src.learning.performance import PerformanceTracker

logger = logging.getLogger(__name__)


@dataclass
class Suggestion:
    category: str  # risk / rebalance / performance / trading
    title: str
    description: str
    priority: str  # high / medium / low
    action: str
    created_at: str = ""
    # Structured Explainable AI fields
    confidence: float = 0.0  # 0-1
    evidence: list[str] | None = None  # evidence IDs or descriptions
    risk_factors: list[str] | None = None
    counter_args: list[str] | None = None
    impact_estimate: str | None = None  # e.g. "预计风险下降5%"


class SuggestionEngine:
    def __init__(
        self,
        performance_tracker: PerformanceTracker,
        parameter_optimizer: ParameterOptimizer,
    ) -> None:
        self._tracker = performance_tracker
        self._optimizer = parameter_optimizer

    async def generate_suggestions(
        self,
        daily_returns: list[float],
        trade_returns: list[float] | None = None,
        current_threshold: float = 0.05,
    ) -> list[dict[str, Any]]:
        suggestions: list[dict[str, Any]] = []
        now = datetime.now().isoformat()

        opt = await self._optimizer.optimize_rebalance_threshold(daily_returns, current_threshold)
        if abs(opt.suggested_threshold - current_threshold) > 0.01:
            suggestions.append({
                "category": "rebalance",
                "title": "调整再平衡阈值",
                "description": opt.reason,
                "priority": "high" if opt.confidence > 0.7 else "medium",
                "action": f"建议将再平衡阈值从 {current_threshold:.1%} 调整为 {opt.suggested_threshold:.1%}",
                "created_at": now,
                "confidence": opt.confidence,
                "evidence": [f"最近{len(daily_returns)}个交易日波动率分析"],
                "risk_factors": [f"市场状态{opt.market_regime}"] if opt.market_regime != "neutral" else [],
                "counter_args": ["若市场风格突变，阈值可能需要进一步调整"],
                "impact_estimate": f"预计触发频率变化{abs(opt.suggested_threshold - current_threshold)/current_threshold:.0%}",
            })

        if len(daily_returns) >= 20:
            metrics = self._tracker.compute_metrics(daily_returns, trade_returns)

            if metrics.max_drawdown_pct > 0.15:
                suggestions.append({
                    "category": "risk",
                    "title": "回撤过大",
                    "description": f"最大回撤 {metrics.max_drawdown_pct:.1%}，超过 15% 警戒线",
                    "priority": "high",
                    "action": "建议设置更严格的最大回撤风控规则，或降低高风险基金配比",
                    "created_at": now,
                    "confidence": min(0.9, metrics.max_drawdown_pct * 3),
                    "evidence": [f"回撤{metrics.max_drawdown_pct:.1%} > 15%警戒线"],
                    "risk_factors": ["若继续下跌可能触发连锁止损"],
                    "counter_args": ["若市场短期反弹，降低仓位可能错过收益"],
                    "impact_estimate": f"降低组合波动率约{metrics.max_drawdown_pct*0.3:.1%}",
                })

            if 0 < metrics.sharpe_ratio < 0.5:
                suggestions.append({
                    "category": "performance",
                    "title": "Sharpe 比率偏低",
                    "description": f"当前 Sharpe {metrics.sharpe_ratio:.2f}，低于 0.5 的理想水平",
                    "priority": "medium",
                    "action": "建议优化持仓结构，增加低相关性基金分散风险",
                    "created_at": now,
                    "confidence": min(0.8, 1 - metrics.sharpe_ratio),
                    "evidence": [f"Sharpe {metrics.sharpe_ratio:.2f}"],
                    "risk_factors": ["低Sharpe意味着风险调整后收益不佳"],
                    "counter_args": ["短期市场风格不匹配可能导致Sharpe失真"],
                    "impact_estimate": "预计提升Sharpe至0.5以上",
                })

            if 0 < metrics.win_rate < 0.4:
                suggestions.append({
                    "category": "trading",
                    "title": "胜率偏低",
                    "description": f"当前胜率 {metrics.win_rate:.1%}，低于 40%",
                    "priority": "medium",
                    "action": "建议减少交易频率，提高入场信号准确性",
                    "created_at": now,
                    "confidence": 0.6,
                    "evidence": [f"胜率{metrics.win_rate:.1%}"],
                    "risk_factors": ["低胜率可能消耗交易成本"],
                    "counter_args": ["若单笔盈亏比高，低胜率也可接受"],
                    "impact_estimate": f"预计交易成本降低{(1-metrics.win_rate)*0.3:.0%}",
                })

            if metrics.profit_factor and metrics.profit_factor < 1.2 and metrics.profit_factor > 0:
                suggestions.append({
                    "category": "trading",
                    "title": "盈亏比偏低",
                    "description": f"当前盈亏比 {metrics.profit_factor:.2f}，低于 1.2",
                    "priority": "medium",
                    "action": "建议提高止盈目标，严格止损纪律",
                    "created_at": now,
                    "confidence": min(0.7, 1 - metrics.profit_factor / 2),
                    "evidence": [f"盈亏比{metrics.profit_factor:.2f} < 1.2"],
                    "risk_factors": ["低盈亏比长期难以盈利"],
                    "counter_args": ["修改止盈止损可能错过趋势行情"],
                    "impact_estimate": f"预计盈亏比提升至{metrics.profit_factor+0.3:.2f}",
                })

        if opt.market_regime == "volatile":
            suggestions.append({
                "category": "risk",
                "title": "市场波动加剧",
                "description": "当前市场处于高波动状态",
                "priority": "high",
                "action": "建议降低仓位，收紧风控参数，增加现金比例",
                "created_at": now,
                "confidence": opt.confidence,
                "evidence": [f"波动率{opt.suggested_threshold:.1%}"],
                "risk_factors": ["高波动市场容易出现极端行情"],
                "counter_args": ["波动率回归后可能错过反弹"],
                "impact_estimate": f"建议仓位降低{min(20, opt.suggested_threshold*100*2):.0f}%",
            })
        elif opt.market_regime == "bear":
            suggestions.append({
                "category": "risk",
                "title": "市场偏弱",
                "description": "当前市场处于弱势状态",
                "priority": "medium",
                "action": "建议防御性配置，增加债券/货币基金比例",
                "created_at": now,
                "confidence": opt.confidence,
                "evidence": [f"市场状态{opt.market_regime}"],
                "risk_factors": ["弱势市场权益类资产承压"],
                "counter_args": ["若市场快速反转，防御配置可能跑输"],
                "impact_estimate": "预计最大回撤降低5-10%",
            })

        if not suggestions:
            suggestions.append({
                "category": "performance",
                "title": "运行正常",
                "description": "各项指标正常，无需调整",
                "priority": "low",
                "action": "继续保持当前策略",
                "created_at": now,
            })

        return suggestions
