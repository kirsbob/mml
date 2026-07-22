from __future__ import annotations

import json
from typing import Any

from src.agent.base import AgentResult
from src.agent.llm_agent import LLMAgent, _safe_json
from src.llm.base import LLMProvider


class FundAgent(LLMAgent):
    def __init__(self, llm: LLMProvider | None = None) -> None:
        super().__init__(
            name="fund",
            description="基金分析Agent: 逐只分析基金业绩、风险、持仓质量",
            llm=llm,
            temperature=0.3,
        )

    @property
    def system_prompt(self) -> str:
        return (
            "你是 FundPilot AI 的基金分析专家。逐只评估基金是否值得继续持有。\n\n"
            "评估维度：\n"
            "1. 业绩表现：近期/中期/长期收益率，是否跑赢基准和同类\n"
            "2. 风险指标：夏普比率、最大回撤、波动率是否在可接受范围\n"
            "3. 规模变化：规模过大可能导致超额收益下降\n"
            "4. 风格漂移：基金投资风格是否与宣称一致\n"
            "5. 综合判断：继续持有/加仓/减仓/观望\n\n"
            "输出格式（JSON only，不要任何额外文字）：\n"
            "{\n"
            '  "evaluated": [\n'
            '    {\n'
            '      "fund_code": "代码", "fund_name": "名称",\n'
            '      "score": 0-100, "verdict": "hold|buy|reduce|sell|watch",\n'
            '      "reason": "判断理由（50字以内）",\n'
            '      "risk_level": "low|medium|high|critical",\n'
            '      "key_metrics": {"return_3m": 0.0, "sharpe": 0.0, "max_drawdown": 0.0},\n'
            '      "confidence": 0.0-1.0\n'
            "    }\n"
            "  ],\n"
            '  "win_count": 0, "lose_count": 0, "avg_confidence": 0.0,\n'
            '  "summary": "基金综合分析摘要（200字以内）"\n'
            "}"
        )

    async def build_user_prompt(self, data: dict[str, Any]) -> str:
        ctx = data.get("context", {})
        positions_raw = ctx.get("positions") or data.get("positions", [])
        analysis_data = ctx.get("analysis", {}).get("fund", {}) if isinstance(ctx.get("analysis"), dict) else {}

        funds_info = []
        for p in positions_raw[:10]:
            code = p.get("fund_code", "")
            metrics = analysis_data.get(code, {}) if isinstance(analysis_data, dict) else {}
            funds_info.append({
                "fund_code": code,
                "fund_name": p.get("fund_name", ""),
                "fund_type": p.get("fund_type", ""),
                "return_pct": _safe_json(p.get("return_pct")),
                "current_value": _safe_json(p.get("current_value")),
                "sharpe": _safe_json(metrics.get("sharpe")),
                "max_drawdown": _safe_json(metrics.get("max_drawdown")),
                "volatility": _safe_json(metrics.get("volatility")),
                "annual_return": _safe_json(metrics.get("annual_return")),
                "benchmark_return": _safe_json(metrics.get("benchmark_return")),
            })

        return json.dumps({
            "funds": funds_info,
            "total_count": len(positions_raw),
            "instruction": f"请逐只分析以上 {len(funds_info)} 只基金，给出持有建议。部分指标为 null 表示数据未获取到。",
        }, ensure_ascii=False, default=str)

    async def fallback_process(self, data: dict[str, Any]) -> AgentResult:
        ctx = data.get("context", {})
        analysis_data_val = ctx.get("analysis", {})
        analysis_data = analysis_data_val.get("fund", {}) if isinstance(analysis_data_val, dict) else {}
        positions_raw = ctx.get("positions") or data.get("positions", [])

        evaluated = []
        for p in positions_raw[:10]:
            code = p.get("fund_code", "")
            ret = p.get("return_pct", 0)
            metrics = analysis_data.get(code, {}) if isinstance(analysis_data, dict) else {}
            evaluated.append({
                "fund_code": code,
                "fund_name": p.get("fund_name", ""),
                "return_pct": ret,
                "sharpe": metrics.get("sharpe"),
                "max_drawdown": metrics.get("max_drawdown"),
                "score": 50,
                "verdict": "hold",
                "reason": "规则模式：数据不足，建议持有观望",
                "risk_level": "medium",
                "confidence": 0.5,
            })

        total_ret = sum((p.get("return_pct", 0) or 0) for p in positions_raw)
        avg_ret = total_ret / len(positions_raw) if positions_raw else 0
        winners = [p for p in evaluated if (p.get("return_pct") or 0) >= 0]
        losers = [p for p in evaluated if (p.get("return_pct") or 0) < 0]

        lines = [f"持仓 {len(evaluated)} 只基金，平均收益率 {avg_ret:.2f}%。"]
        if winners:
            lines.append(f"盈利基金 {len(winners)} 只。")
        if losers:
            lines.append(f"亏损基金 {len(losers)} 只。")

        return AgentResult(success=True, data={
            "summary": " ".join(lines),
            "evaluated": evaluated,
            "win_count": len(winners),
            "lose_count": len(losers),
            "avg_confidence": 0.5,
        })
