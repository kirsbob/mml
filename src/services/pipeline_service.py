from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

from src.analysis.engine import AnalysisEngine
from src.analysis.position import analyze_portfolio_positions
from src.analysis.risk_engine import RiskEngine
from src.analysis.base import AnalysisPeriod
from src.agent.manager import ManagerAgent
from src.agent.summary_agent import SummaryAgent
from src.core.config import settings
from src.data.coordinator import DataCoordinator
from src.learning.optimizer import ParameterOptimizer
from src.learning.performance import PerformanceTracker
from src.learning.suggestions import SuggestionEngine
from src.notification.service import NotificationService
from src.notification.templates import render_daily_email
from src.repository.fund_repository import FundRepository
from src.repository.nav_repository import NavHistoryRepository
from src.repository.risk_repository import RiskAlertRepository
from src.trading.engine import TradingEngine

logger = logging.getLogger(__name__)


class PipelineService:
    """Orchestrates the daily auto pipeline: collect -> analyze -> risk
    -> suggestions -> AI summary -> (optional) email notify."""

    def __init__(
        self,
        coordinator: DataCoordinator,
        analysis_engine: AnalysisEngine,
        trading_engine: TradingEngine,
        performance_tracker: PerformanceTracker,
        parameter_optimizer: ParameterOptimizer,
        suggestion_engine: SuggestionEngine,
        notification: NotificationService,
        summary_agent: SummaryAgent,
        fund_repo: FundRepository,
        nav_repo: NavHistoryRepository,
        risk_alert_repo: RiskAlertRepository,
        risk_engine: RiskEngine | None = None,
        manager_agent: ManagerAgent | None = None,
    ) -> None:
        self._coordinator = coordinator
        self._analysis_engine = analysis_engine
        self._trading_engine = trading_engine
        self._tracker = performance_tracker
        self._optimizer = parameter_optimizer
        self._suggestions = suggestion_engine
        self._notification = notification
        self._summary_agent = summary_agent
        self._fund_repo = fund_repo
        self._nav_repo = nav_repo
        self._risk_alert_repo = risk_alert_repo
        self._risk_engine = risk_engine
        self._manager_agent = manager_agent

    async def _parse_time(self, key: str) -> tuple[int, int]:
        s = getattr(settings, key, "00:00")
        h, m = s.split(":")
        return int(h), int(m)

    def _period_label(self) -> str:
        now = datetime.now()
        hour = now.hour
        if hour < 11:
            return "盘前分析"
        if hour < 15:
            return "尾盘建议"
        return "每日复盘"

    async def run(
        self,
        user_id: int | None = None,
        collect_navs: bool | None = None,
        send_email: bool | None = None,
    ) -> dict[str, Any]:
        user_id = user_id or settings.pipeline_user_id
        collect = settings.pipeline_collect_navs if collect_navs is None else collect_navs
        send = settings.pipeline_send_email if send_email is None else send_email

        started = datetime.now()
        result: dict[str, Any] = {"started_at": started.isoformat(), "steps": {}}

        # 1) Data collection
        collect_result = {"skipped": True}
        if collect:
            collect_result = await self._collect_data()
        result["steps"]["collect"] = collect_result

        # 2) Portfolio snapshot
        summary_obj = await self._trading_engine.get_portfolio_summary(user_id)
        summary = summary_obj.account
        positions = await self._enrich_positions(summary_obj.positions)
        result["steps"]["portfolio"] = {
            "total_value": summary.get("total_value"),
            "total_return": summary.get("total_return"),
            "return_pct": summary.get("return_pct"),
            "position_count": summary.get("position_count"),
        }

        # 3a) Position analysis (仓位分析)
        position_result = analyze_portfolio_positions(
            total_value=summary.get("total_value", 0) or 0,
            positions=positions,
        )
        result["steps"]["position"] = position_result

        # 3b) Analyze held funds (writes fund_analysis)
        analyze_result = await self._analyze_holdings(positions)
        result["steps"]["analyze"] = analyze_result

        # 4) Daily returns for learning
        daily_returns = await self._tracker.compute_portfolio_daily_returns(
            self._trading_engine, self._nav_repo, user_id, days=30,
        )

        # 4) Optimization
        opt = await self._optimizer.optimize_rebalance_threshold(
            daily_returns=daily_returns, base_threshold=0.05,
        )
        optimization = {
            "market_regime": opt.market_regime,
            "current_threshold": 0.05,
            "suggested_threshold": opt.suggested_threshold,
            "confidence": opt.confidence,
            "reason": opt.reason,
            "data_points": len(daily_returns),
        }
        result["steps"]["optimization"] = optimization

        # 5) Suggestions + alerts
        suggestions = await self._suggestions.generate_suggestions(
            daily_returns=daily_returns, trade_returns=None, current_threshold=opt.suggested_threshold,
        )
        try:
            alerts = await self._risk_alert_repo.list_unresolved(user_id)
            alerts_data = [self._alert_to_dict(a) for a in alerts]
        except Exception as e:
            logger.warning("Failed to load alerts: %s", e)
            alerts_data = []

        # Evaluate portfolio-level risk rules
        portfolio_alerts: list[dict[str, Any]] = []
        if self._risk_engine:
            try:
                portfolio_rules = await self._risk_engine.evaluate_portfolio_rules(user_id, positions)
                for ev in portfolio_rules:
                    if ev.triggered:
                        portfolio_alerts.append({
                            "severity": ev.severity,
                            "title": ev.message,
                            "description": ev.message,
                        })
            except Exception as e:
                logger.warning("Portfolio risk evaluation failed: %s", e)

        alerts_data = portfolio_alerts + alerts_data
        result["steps"]["suggestions"] = suggestions
        result["steps"]["alerts"] = alerts_data

        # 5a) Agent pipeline (multi-agent analysis)
        agent_result = await self._run_agents({
            "positions": positions,
            "portfolio": summary,
            "position": position_result,
            "suggestions": suggestions,
            "optimization": optimization,
            "alerts": alerts_data,
        })
        result["steps"]["agents"] = agent_result

        # 6) AI summary
        try:
            ai_summary = await self._summary_agent.summarize(
                portfolio_name="默认组合",
                summary=summary,
                positions=positions,
                suggestions=suggestions,
                optimization=optimization,
                alerts=alerts_data,
                period_label=self._period_label(),
            )
        except Exception as e:
            logger.warning("Summary agent failed: %s", e)
            ai_summary = ""
        result["steps"]["ai_summary"] = ai_summary

        # 7) Optional email
        email_status = {"skipped": True}
        if send:
            ok = await self._notification.send_daily_digest(
                portfolio_name="默认组合",
                summary=summary,
                positions=positions,
                suggestions=suggestions,
                optimization=optimization,
                alerts=alerts_data,
                ai_summary=ai_summary,
                period_label=self._period_label(),
            )
            email_status = {"sent": ok, "to": settings.smtp_to or ""}
        result["steps"]["email"] = email_status

        result["started_at"] = started.isoformat()
        result["finished_at"] = datetime.now().isoformat()
        result["duration_sec"] = (datetime.now() - started).total_seconds()
        logger.info("Pipeline run complete in %.1fs", result["duration_sec"])
        return result

    async def _collect_data(self) -> dict[str, Any]:
        report: dict[str, Any] = {}
        try:
            navs_result = await self._coordinator.collect_all_navs()
            report["nav_success"] = sum(r.success for r in navs_result)
            report["nav_failed"] = sum(r.failed for r in navs_result)
        except Exception as e:
            logger.error("Collect navs failed: %s", e)
            report["nav_error"] = str(e)

        try:
            news_result = await self._coordinator.collect_news(keywords="基金", page_size=5)
            report["news"] = news_result.success
        except Exception as e:
            logger.warning("Collect news failed: %s", e)
            report["news_error"] = str(e)

        try:
            funds = await self._fund_repo.list_all()
            codes = [f.code for f in funds[:8]]
            if codes:
                ann_results = await self._coordinator.collect_announcements(codes)
                report["announcements"] = sum(r.success for r in ann_results)
        except Exception as e:
            logger.warning("Collect announcements failed: %s", e)
            report["ann_errors"] = str(e)

        return report

    async def _analyze_holdings(self, positions: list[dict[str, Any]]) -> dict[str, Any]:
        """对持仓中的每只基金跑分析引擎，写入 fund_analysis。"""
        results = []
        ok = 0
        failed = 0
        for p in positions:
            fid = p.get("fund_id")
            if not fid:
                continue
            fund = await self._fund_repo.get(fid)
            if not fund:
                failed += 1
                continue
            try:
                ar = await self._analysis_engine.analyze_fund(fund, AnalysisPeriod.MONTH)
                results.append({
                    "fund_code": ar.fund_code,
                    "created": ar.created,
                    "metrics": ar.metrics_count,
                    "errors": ar.errors,
                    "max_risk_severity": ar.max_risk_severity,
                })
                if ar.created:
                    ok += 1
                else:
                    failed += 1
            except Exception as e:
                failed += 1
                logger.warning("Analyze fund %s failed: %s", fund.code, e)
        return {"analyzed": ok, "failed": failed, "details": results}

    async def _enrich_positions(self, positions: list[dict[str, Any]]) -> list[dict[str, Any]]:
        enriched = []
        for p in positions:
            fid = p.get("fund_id")
            fund = await self._fund_repo.get(fid) if fid else None
            enriched.append({
                "fund_id": fid,
                "fund_code": fund.code if fund else "",
                "fund_name": fund.name if fund else "",
                "shares": p.get("shares"),
                "avg_cost": p.get("avg_cost"),
                "total_cost": p.get("total_cost"),
                "current_price": p.get("current_price"),
                "current_value": p.get("current_value"),
                "total_return": p.get("total_return"),
                "return_pct": p.get("return_pct"),
            })
        return enriched

    def _alert_to_dict(self, a: Any) -> dict[str, Any]:
        return {
            "id": getattr(a, "id", None),
            "severity": getattr(a, "severity", "warning"),
            "title": getattr(a, "title", ""),
            "description": getattr(a, "description", ""),
        }

    async def _run_agents(self, context: dict[str, Any]) -> dict[str, Any]:
        if not self._manager_agent:
            return {"skipped": True, "reason": "ManagerAgent not configured"}
        try:
            result = await self._manager_agent.process({
                "task_type": "daily_analysis",
                "context": context,
                "positions": context.get("positions", []),
                "suggestions": context.get("suggestions", []),
                "optimization": context.get("optimization", {}),
                "alerts": context.get("alerts", []),
            })
            if result.success:
                ctx = result.data
                summaries = {}
                for name in ("market", "news", "macro", "fund", "policy", "sentiment", "research", "risk", "strategy", "portfolio", "report", "learning", "scheduler"):
                    agent_data = ctx.get(name) if isinstance(ctx, dict) else None
                    if agent_data and isinstance(agent_data, dict):
                        summaries[name] = agent_data.get("summary", "")
                return {"success": True, "results": summaries}
            else:
                return {"success": False, "error": result.error}
        except Exception as e:
            logger.exception("Agent pipeline failed")
            return {"success": False, "error": str(e)}

    async def build_digest(
        self,
        user_id: int | None = None,
    ) -> dict[str, Any]:
        """生成邮件预览（不采集、不实际发送）。返回 html/text 与结构化数据。"""
        user_id = user_id or settings.pipeline_user_id

        summary_obj = await self._trading_engine.get_portfolio_summary(user_id)
        summary = summary_obj.account
        positions = await self._enrich_positions(summary_obj.positions)

        daily_returns = await self._tracker.compute_portfolio_daily_returns(
            self._trading_engine, self._nav_repo, user_id, days=30,
        )
        opt = await self._optimizer.optimize_rebalance_threshold(
            daily_returns=daily_returns, base_threshold=0.05,
        )
        optimization = {
            "market_regime": opt.market_regime,
            "current_threshold": 0.05,
            "suggested_threshold": opt.suggested_threshold,
            "confidence": opt.confidence,
            "reason": opt.reason,
            "data_points": len(daily_returns),
        }
        suggestions = await self._suggestions.generate_suggestions(
            daily_returns=daily_returns, trade_returns=None,
            current_threshold=opt.suggested_threshold,
        )

        position_result = analyze_portfolio_positions(
            total_value=summary.get("total_value", 0) or 0,
            positions=positions,
        )

        try:
            alerts = await self._risk_alert_repo.list_unresolved(user_id)
            alerts_data = [self._alert_to_dict(a) for a in alerts]
        except Exception as e:
            logger.warning("Failed to load alerts: %s", e)
            alerts_data = []

        period_label = self._period_label()
        try:
            ai_summary = await self._summary_agent.summarize(
                portfolio_name="默认组合",
                summary=summary,
                positions=positions,
                suggestions=suggestions,
                optimization=optimization,
                alerts=alerts_data,
                period_label=period_label,
            )
        except Exception as e:
            logger.warning("Summary agent failed: %s", e)
            ai_summary = ""
        html, text = render_daily_email(
            portfolio_name="默认组合",
            summary=summary,
            positions=positions,
            suggestions=suggestions,
            optimization=optimization,
            alerts=alerts_data,
            ai_summary=ai_summary,
            period_label=period_label,
        )

        # run agents for digest too
        agent_result = await self._run_agents({
            "positions": positions,
            "portfolio": summary,
            "position": position_result,
            "suggestions": suggestions,
            "optimization": optimization,
            "alerts": alerts_data,
        })

        return {
            "html": html,
            "text": text,
            "summary": summary,
            "positions": positions,
            "suggestions": suggestions,
            "optimization": optimization,
            "alerts": alerts_data,
            "ai_summary": ai_summary,
            "position": position_result,
            "agents": agent_result,
        }