from __future__ import annotations

from typing import Any

from src.agent.base import AgentResult, BaseAgent


class RiskAgent(BaseAgent):
    def __init__(self) -> None:
        super().__init__(name="risk", description="风控Agent: 评估持仓风险、触发告警")

    async def process(self, data: dict[str, Any]) -> AgentResult:
        ctx = data.get("context", {})
        alerts = ctx.get("alerts") or data.get("alert_data", [])
        positions = ctx.get("positions") or data.get("positions", [])

        alert_count = len(alerts)
        critical = [a for a in alerts if a.get("severity") == "critical"]
        errors = [a for a in alerts if a.get("severity") == "error"]

        lines = []
        lines.append(f"风控告警：{alert_count} 条")
        if critical:
            lines.append(f"严重告警 {len(critical)} 条：{'; '.join(a.get('title','') for a in critical[:3])}")
        if errors:
            lines.append(f"错误告警 {len(errors)} 条：{'; '.join(a.get('title','') for a in errors[:3])}")

        if not alerts:
            lines.append("✅ 当前无未解决告警。")

        return AgentResult(success=True, data={
            "summary": " ".join(lines),
            "alert_count": alert_count,
            "critical_count": len(critical),
            "has_alerts": alert_count > 0,
        })
