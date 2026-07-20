from __future__ import annotations

import json
import logging
from typing import Any

from src.llm.base import LLMProvider

logger = logging.getLogger(__name__)


SYSTEM_PROMPT = (
    "你是 FundPilot AI 的投资分析助手。根据用户持仓、市场状态、风控告警和再平衡建议，"
    "用简洁中文给出综合判断。输出包含：1) 市场研判（2-3句）；2) 持仓点评（指出风险和亮点）；"
    "3) 操作建议（是否调仓、关注什么）。不要给出具体买卖代码，只给出方向性建议。"
    "总计不超过 250 字。"
)


class SummaryAgent:
    """LLM-based portfolio/market summary agent with graceful fallback."""

    def __init__(self, llm: LLMProvider | None = None) -> None:
        self._llm = llm

    async def summarize(
        self,
        portfolio_name: str,
        summary: dict[str, Any],
        positions: list[dict[str, Any]],
        suggestions: list[dict[str, Any]],
        optimization: dict[str, Any],
        alerts: list[dict[str, Any]],
        period_label: str = "每日复盘",
    ) -> str:
        prompt = _build_prompt(
            portfolio_name, summary, positions, suggestions, optimization, alerts, period_label
        )

        if self._llm is None:
            logger.info("LLM disabled; returning rule-based fallback summary")
            return _fallback_summary(summary, suggestions, optimization, alerts, period_label)

        try:
            content = await self._llm.chat([
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ], temperature=0.4)
            if content and content.strip():
                return content.strip()
        except Exception as e:
            logger.error("LLM summary failed: %s", e)

        return _fallback_summary(summary, suggestions, optimization, alerts, period_label)


def _build_prompt(
    portfolio_name: str,
    summary: dict[str, Any],
    positions: list[dict[str, Any]],
    suggestions: list[dict[str, Any]],
    optimization: dict[str, Any],
    alerts: list[dict[str, Any]],
    period_label: str,
) -> str:
    pos_brief = "; ".join(
        f"{p.get('fund_code','?')}({p.get('return_pct',0):.1f}%)" if isinstance(p.get("return_pct"), (int, float))
        else f"{p.get('fund_code','?')}"
        for p in positions
    )
    sug_brief = "; ".join(f"{s.get('title')}（{s.get('priority')}）" for s in (suggestions or []))
    alert_brief = "; ".join(f"[{a.get('severity')}] {a.get('title')}" for a in (alerts or []))
    opt_brief = (
        f"市场状态:{optimization.get('market_regime','neutral')} "
        f"建议阈值:{optimization.get('suggested_threshold','?')}"
    ) if optimization else "未生成优化"
    payload = {
        "组合": portfolio_name,
        "时段": period_label,
        "账户": summary,
        "持仓": positions[:12],
        "建议": suggestions,
        "优化": optimization,
        "告警": alerts[:10],
        "持仓简表": pos_brief,
        "建议简表": sug_brief,
        "告警简表": alert_brief,
        "优化简表": opt_brief,
    }
    return json.dumps(payload, ensure_ascii=False, default=str)


def _fallback_summary(
    summary: dict[str, Any],
    suggestions: list[dict[str, Any]],
    optimization: dict[str, Any],
    alerts: list[dict[str, Any]],
    period_label: str,
) -> str:
    return_pct = summary.get("return_pct", 0)
    regime = optimization.get("market_regime", "neutral")
    high = [s for s in (suggestions or []) if s.get("priority") == "high"]
    medium = [s for s in (suggestions or []) if s.get("priority") == "medium"]
    parts = [f"【{period_label}】当前收益率 {return_pct:.2f}%，市场状态 {regime}。"]
    if alerts:
        parts.append(f"风控告警 {len(alerts)} 条，请关注高优先事项。")
    if high:
        parts.append("高优先建议：" + "；".join(s.get("title", "") for s in high))
    elif medium:
        parts.append("建议关注：" + "；".join(s.get("title", "") for s in medium))
    else:
        parts.append("各项指标正常，可继续保持当前策略。")
    return "\n".join(parts)