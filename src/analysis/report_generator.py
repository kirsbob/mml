from __future__ import annotations

import logging
from datetime import date, datetime, timezone
from decimal import Decimal

from src.analysis.rebalance_engine import RebalanceEngine
from src.models.report import Report
from src.repository.analysis_repository import FundAnalysisRepository
from src.repository.fund_repository import FundRepository
from src.repository.nav_repository import NavHistoryRepository
from src.repository.portfolio_repository import PortfolioFundRepository, PortfolioRepository
from src.repository.report_repository import ReportRepository
from src.repository.risk_repository import RiskAlertRepository

logger = logging.getLogger(__name__)


class ReportGenerator:
    def __init__(
        self,
        report_repo: ReportRepository,
        fund_repo: FundRepository,
        analysis_repo: FundAnalysisRepository,
        portfolio_repo: PortfolioRepository,
        portfolio_fund_repo: PortfolioFundRepository,
        risk_alert_repo: RiskAlertRepository,
        rebalance_engine: RebalanceEngine,
        nav_repo: NavHistoryRepository,
    ) -> None:
        self._report_repo = report_repo
        self._fund_repo = fund_repo
        self._analysis_repo = analysis_repo
        self._portfolio_repo = portfolio_repo
        self._portfolio_fund_repo = portfolio_fund_repo
        self._risk_alert_repo = risk_alert_repo
        self._rebalance_engine = rebalance_engine
        self._nav_repo = nav_repo

    async def generate_daily_report(self, user_id: int, portfolio_id: int) -> Report:
        report = await self._build_base(user_id, portfolio_id, "daily")
        sections: list[str] = []

        mr = await self._build_market_review()
        report.market_review = mr
        sections.append(f"## 市场回顾\n\n{mr}")

        fa = await self._build_fund_analysis(user_id, portfolio_id)
        report.fund_analysis = fa
        sections.append(f"## 基金分析\n\n{fa}")

        pa = await self._build_portfolio_analysis(portfolio_id)
        report.portfolio_analysis = pa
        sections.append(f"## 组合分析\n\n{pa}")

        ra, alerts = await self._build_risk_analysis(user_id, portfolio_id)
        report.risk_analysis = ra
        if alerts:
            sections.append(f"## 风控告警\n\n{alerts}")

        report.content_markdown = "\n\n---\n\n".join(sections)
        report.summary = await self._build_summary(report)
        report.is_generated = True
        report.generated_at = datetime.now(timezone.utc).isoformat()
        return await self._report_repo.add(report)

    async def generate_weekly_report(self, user_id: int, portfolio_id: int) -> Report:
        report = await self._build_base(user_id, portfolio_id, "weekly")
        sections: list[str] = []

        mr = await self._build_market_review()
        report.market_review = mr
        sections.append(f"## 市场回顾\n\n{mr}")

        fa = await self._build_fund_analysis(user_id, portfolio_id)
        report.fund_analysis = fa
        sections.append(f"## 基金分析\n\n{fa}")

        pa = await self._build_portfolio_analysis(portfolio_id)
        report.portfolio_analysis = pa
        sections.append(f"## 组合分析\n\n{pa}")

        ra, alerts = await self._build_risk_analysis(user_id, portfolio_id)
        report.risk_analysis = ra
        if alerts:
            sections.append(f"## 风控告警\n\n{alerts}")

        sg = await self._build_suggestions(user_id, portfolio_id)
        report.suggestions = sg
        sections.append(f"## 下阶段建议\n\n{sg}")

        report.content_markdown = "\n\n---\n\n".join(sections)
        report.summary = await self._build_summary(report)
        report.is_generated = True
        report.generated_at = datetime.now(timezone.utc).isoformat()
        return await self._report_repo.add(report)

    async def generate_monthly_report(self, user_id: int, portfolio_id: int) -> Report:
        report = await self._build_base(user_id, portfolio_id, "monthly")
        sections: list[str] = []

        mr = await self._build_market_review()
        report.market_review = mr
        sections.append(f"## 市场回顾\n\n{mr}")

        fa = await self._build_fund_analysis(user_id, portfolio_id)
        report.fund_analysis = fa
        sections.append(f"## 基金分析\n\n{fa}")

        pa = await self._build_portfolio_analysis(portfolio_id)
        report.portfolio_analysis = pa
        sections.append(f"## 组合分析\n\n{pa}")

        ra, alerts = await self._build_risk_analysis(user_id, portfolio_id)
        report.risk_analysis = ra
        if alerts:
            sections.append(f"## 风控告警\n\n{alerts}")

        sg = await self._build_suggestions(user_id, portfolio_id)
        report.suggestions = sg
        sections.append(f"## 下阶段建议\n\n{sg}")

        report.content_markdown = "\n\n---\n\n".join(sections)
        report.summary = await self._build_summary(report)
        report.is_generated = True
        report.generated_at = datetime.now(timezone.utc).isoformat()
        return await self._report_repo.add(report)

    async def _build_base(self, user_id: int, portfolio_id: int, report_type: str) -> Report:
        portfolio = await self._portfolio_repo.get(portfolio_id)
        name = portfolio.name if portfolio else f"Portfolio#{portfolio_id}"
        return Report(
            user_id=user_id,
            portfolio_id=portfolio_id,
            report_type=report_type,
            report_date=date.today(),
            title=f"{report_type.capitalize()} Report - {name} ({date.today().isoformat()})",
        )

    async def _build_market_review(self) -> str:
        return "市场整体表现平稳，主要指数维持在合理区间。"

    async def _build_fund_analysis(self, user_id: int, portfolio_id: int) -> str:
        pfs = await self._portfolio_fund_repo.list_by_portfolio(portfolio_id)
        if not pfs:
            return "组合中暂无基金。"
        lines: list[str] = []
        for pf in pfs:
            fund = await self._fund_repo.get(pf.fund_id)
            if not fund:
                continue
            name = f"{fund.code} {fund.name}"
            analysis = await self._analysis_repo.get_latest_by_fund(pf.fund_id)
            if analysis:
                sharpe_str = self._fmt(analysis.sharpe) if analysis.sharpe is not None else "N/A(数据不足)"
                lines.append(
                    f"- **{name}** — 收益率 {self._pct(analysis.return_rate)}, "
                    f"Sharpe {sharpe_str}, "
                    f"最大回撤 {self._pct(analysis.max_drawdown)}"
                )
            else:
                lines.append(f"- **{name}** — 暂无分析数据")
        return "\n".join(lines) if lines else "组合中暂无基金。"

    async def _build_portfolio_analysis(self, portfolio_id: int) -> str:
        pfs = await self._portfolio_fund_repo.list_by_portfolio(portfolio_id)
        if not pfs:
            return "组合中暂无基金。"
        lines: list[str] = ["| 基金 | 目标配比 | 当前配比 | 偏差 |", "|------|----------|----------|------|"]
        for pf in pfs:
            fund = await self._fund_repo.get(pf.fund_id)
            name = fund.name if fund else f"Fund#{pf.fund_id}"
            target = f"{pf.target_pct:.0%}" if pf.target_pct else "-"
            current = f"{pf.current_pct:.0%}" if pf.current_pct else "-"
            dev = pf.current_pct - pf.target_pct if (pf.current_pct and pf.target_pct) else Decimal("0")
            dev_str = f"{dev:+.2%}"
            lines.append(f"| {name} | {target} | {current} | {dev_str} |")
        return "\n".join(lines) if lines else "组合中暂无基金。"

    async def _build_risk_analysis(self, user_id: int, portfolio_id: int) -> tuple[str, str]:
        alerts = await self._risk_alert_repo.list_unresolved(user_id)
        if not alerts:
            return "当前无未解决的风控告警。", ""
        lines: list[str] = [f"发现 {len(alerts)} 个未解决风控告警：\n"]
        alert_lines: list[str] = []
        for a in alerts:
            lines.append(f"- [{a.severity.upper()}] {a.title}")
            alert_lines.append(f"- **{a.severity.upper()}**: {a.title}")
        return "\n".join(lines), "\n".join(alert_lines)

    async def _build_suggestions(self, user_id: int, portfolio_id: int) -> str:
        portfolio = await self._portfolio_repo.get(portfolio_id)
        if not portfolio:
            return "组合不存在。"
        pfs = await self._portfolio_fund_repo.list_by_portfolio(portfolio_id)
        if not pfs:
            return "组合中暂无基金，建议先添加基金。"
        suggestion = await self._rebalance_engine.suggest_rebalance(portfolio, pfunds=pfs)
        if suggestion.total_trades == 0:
            return "当前组合配置合理，无需调整。"
        lines: list[str] = [f"建议进行 {suggestion.total_trades} 笔调仓：\n"]
        for a in suggestion.actions:
            lines.append(f"- {a.action.upper()} {a.fund_name}: 当前 {a.current_weight:.0%} → 目标 {a.target_weight:.0%} ({a.reason})")
        lines.append(f"\n预计买入 {suggestion.total_buy:.2f}, 卖出 {suggestion.total_sell:.2f}")
        return "\n".join(lines)

    async def _build_summary(self, report: Report) -> str:
        parts: list[str] = []
        if report.market_review and "平稳" not in report.market_review:
            parts.append(report.market_review[:80])
        parts.append(f"报告类型: {report.report_type}")
        if report.risk_analysis and "未解决" not in report.risk_analysis:
            parts.append(report.risk_analysis[:80])
        return " | ".join(parts) if parts else f"{report.report_type.capitalize()} report generated."

    def _pct(self, val: Decimal | None) -> str:
        if val is None:
            return "-"
        return f"{val:.2%}"

    def _fmt(self, val: Decimal | None) -> str:
        if val is None:
            return "-"
        return f"{val:.2f}"
