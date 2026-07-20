from __future__ import annotations

from typing import Any

from src.agent.base import AgentResult, BaseAgent


class MacroAgent(BaseAgent):
    def __init__(self) -> None:
        super().__init__(name="macro", description="宏观分析Agent: 分析宏观经济指标")

    async def process(self, data: dict[str, Any]) -> AgentResult:
        ctx = data.get("context", {})
        macro = ctx.get("macro", {}) or data.get("macro_data", {})

        cpi = macro.get("cpi")
        pmi = macro.get("pmi")

        lines = []
        if pmi:
            lines.append(f"制造业PMI：{float(pmi):.1f}" if isinstance(pmi, (int, float)) else f"PMI：{pmi}")
        if cpi:
            lines.append(f"CPI：{float(cpi):.2%}" if isinstance(cpi, (int, float)) else f"CPI：{cpi}")
        if not lines:
            lines.append("宏观数据暂未接入。")

        return AgentResult(success=True, data={
            "summary": " ".join(lines),
            "cpi": cpi, "pmi": pmi,
        })
