from __future__ import annotations

import logging
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from src.analysis.engine import AnalysisEngine
from src.analysis.position import analyze_portfolio_positions
from src.analysis.risk_engine import RiskEngine
from src.analysis.base import AnalysisPeriod
from src.agent.manager import ManagerAgent
from src.agent.summary_agent import SummaryAgent
from src.core.config import settings
from src.data.coordinator import DataCoordinator
from src.data.macro_source import MacroDataCollector
from src.data.eastmoney_direct import EastMoneyDirectSource
from src.data.market_snapshot import MarketDataCollector
from src.analysis.manager_detector import ManagerChangeDetector
from src.learning.optimizer import ParameterOptimizer
from src.learning.performance import PerformanceTracker
from src.learning.suggestions import SuggestionEngine
from src.notification.service import NotificationService
from src.notification.templates import render_daily_email
from src.notification.channels import broadcast
from src.repository.fund_repository import FundRepository
from src.repository.nav_repository import NavHistoryRepository
from src.repository.risk_repository import RiskAlertRepository
from src.models.risk import RiskAlert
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

    def _period_label(self) -> str:
        tz = ZoneInfo(settings.timezone)
        now = datetime.now(tz)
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

        # 1a) Refresh NAV from EastMoney direct API
        nav_refresh_result = await self._refresh_nav_data()
        result["steps"]["nav_refresh"] = nav_refresh_result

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

        # 2a) Manager change detection
        manager_changes: list[dict[str, Any]] = []
        try:
            if positions:
                logger.info("Manager change check: scanning %d positions", len(positions))
                changes = await self._check_manager_changes(positions, user_id)
                manager_changes = [
                    {"fund_code": c.fund_code, "old": c.old_manager, "new": c.new_manager, "severity": c.severity}
                    for c in changes
                ]
                result["steps"]["manager_changes"] = {
                    "checked": len(positions),
                    "changes_detected": len(changes),
                    "details": manager_changes,
                    "note": "已执行检查" if positions else "无持仓，跳过检查",
                }
                if changes:
                    logger.warning("Manager changes detected: %d fund(s)", len(changes))
                    try:
                        for c in changes:
                            await broadcast(
                                title=f"[FundPilot] 基金经理变更: {c.fund_code}",
                                body=f"基金 {c.fund_code} 基金经理变动: {c.old_manager or '未知'} → {c.new_manager}。建议关注基金后续表现。",
                            )
                    except Exception:
                        logger.debug("Broadcast notification skipped (no channels configured)")
                else:
                    logger.info("Manager change check complete: no changes detected across %d positions", len(positions))
            else:
                logger.info("Manager change check: no positions to scan, skipped")
                result["steps"]["manager_changes"] = {
                    "checked": 0,
                    "changes_detected": 0,
                    "details": [],
                    "note": "无持仓，跳过检查",
                }
        except Exception as e:
            logger.warning("Manager change detection failed: %s", e)
            result["steps"]["manager_changes"] = {"error": str(e), "note": f"检查失败: {e}"}

        # 3a) Position analysis (仓位分析)
        position_result = analyze_portfolio_positions(
            total_value=summary.get("total_value", 0) or 0,
            positions=positions,
        )
        result["steps"]["position"] = position_result

        # 3b) Analyze held funds (writes fund_analysis)
        analyze_result = await self._analyze_holdings(positions)
        # Merge per-fund risk metrics into positions for email template
        for detail in analyze_result.get("details", []):
            metrics = detail.get("fund_metrics", {})
            if metrics:
                for p in positions:
                    if p.get("fund_code") == detail.get("fund_code"):
                        p["sharpe"] = metrics.get("sharpe")
                        p["max_drawdown"] = metrics.get("max_drawdown")
                        p["volatility"] = metrics.get("volatility")
                        p["annual_return"] = metrics.get("annual_return")
                        break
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

        # 5aa) Macro data collection
        macro_data: dict[str, Any] = {}
        try:
            collector = MacroDataCollector()
            snap = await collector.fetch_all()
            macro_data = snap.to_dict()
            result["steps"]["macro"] = macro_data
        except Exception as e:
            logger.warning("Macro data collection failed: %s", e)
            result["steps"]["macro"] = {"error": str(e)}

        # 5a) Agent pipeline (multi-agent analysis)
        agent_result = await self._run_agents({
            "positions": positions,
            "portfolio": summary,
            "position": position_result,
            "suggestions": suggestions,
            "optimization": optimization,
            "alerts": alerts_data,
            "macro_data": macro_data,
        })
        result["steps"]["agents"] = agent_result

        # 6) AI summary
        news_items = await self._fetch_news_for_summary(positions)
        market_snapshot = await self._fetch_market_snapshot()

        # 6a) Market data collection (real-time indices, sectors, flows)
        market_data: dict[str, Any] = {}
        try:
            collector = MarketDataCollector()
            snap = await collector.fetch_all()
            market_data = {
                "indices": snap.indices,
                "hot_sectors": snap.hot_sectors,
                "capital_flows": snap.capital_flows,
                "market_breadth": snap.market_breadth,
                "sentiment_score": snap.sentiment_score,
            }
        except Exception as e:
            logger.warning("Market snapshot collection failed: %s", e)
        try:
            ai_summary = await self._summary_agent.summarize(
                portfolio_name="默认组合",
                summary=summary,
                positions=positions,
                suggestions=suggestions,
                optimization=optimization,
                alerts=alerts_data,
                period_label=self._period_label(),
                news_items=news_items,
            )
        except Exception as e:
            logger.warning("Summary agent failed: %s", e)
            ai_summary = ""
        result["steps"]["ai_summary"] = ai_summary
        result["steps"]["market_snapshot"] = market_snapshot

        # 7a) Compute period returns
        period_returns = await self._compute_period_returns(positions, user_id)

        # 7b) Build news references from agent results
        news_references = self._extract_news_references(agent_result)

        # 7c) Build macro indicators list
        macro_indicators = self._build_macro_indicators(macro_data)

        # 7d) Build actionable suggestions (per-fund direction + trigger)
        actionable_suggestions = self._build_actionable_suggestions(positions, suggestions, summary, position_result)

        # 7e) Build tomorrow outlook
        tomorrow_outlook = self._build_tomorrow_outlook(agent_result)

        # 7f) Get advice stats
        advice_stats = await self._get_advice_stats()

        # 7g) Manager change status
        manager_change_status = result.get("steps", {}).get("manager_changes", None)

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
                position_analysis=position_result,
                market_snapshot=market_snapshot,
                market_data=market_data,
                period_returns=period_returns,
                news_references=news_references,
                macro_indicators=macro_indicators,
                advice_stats=advice_stats,
                manager_change_status=manager_change_status,
                actionable_suggestions=actionable_suggestions,
                tomorrow_outlook=tomorrow_outlook,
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

    async def _refresh_nav_data(self) -> dict[str, Any]:
        """Refresh NAV data from EastMoney direct API (more reliable than AKShare)."""
        try:
            funds = await self._fund_repo.list_all()
        except Exception:
            return {"skipped": True, "reason": "cannot list funds"}
        codes = [f.code for f in funds if f.code]
        if not codes:
            return {"skipped": True, "reason": "no funds"}

        source = EastMoneyDirectSource()
        results = await source.refresh_holdings_nav(codes)

        from src.models.nav import NavHistory
        from sqlalchemy import select

        new_count = 0
        for code, nav_list in results.items():
            r = await self._fund_repo._session.execute(select(self._fund_repo._model()).where(self._fund_repo._model().code == code))
            fund = r.scalar_one_or_none()
            if not fund:
                continue
            for item in nav_list:
                old = await self._nav_repo._session.execute(
                    select(NavHistory).where(
                        NavHistory.fund_id == fund.id,
                        NavHistory.nav_date == item["nav_date"],
                    ).limit(1)
                )
                if old.scalar_one_or_none():
                    continue
                self._nav_repo._session.add(NavHistory(
                    fund_id=fund.id, nav_date=item["nav_date"],
                    unit_nav=item["unit_nav"],
                ))
                new_count += 1
        if new_count:
            await self._nav_repo._session.commit()
        return {"refreshed": len(results), "new_navs": new_count}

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
                ar = await self._analysis_engine.analyze_fund(fund, AnalysisPeriod.HALF_YEAR)
                fund_metrics = {}
                try:
                    from src.repository.analysis_repository import FundAnalysisRepository
                    analysis_repo = FundAnalysisRepository(self._analysis_engine._analysis_repo._session)
                    latest_analysis = await analysis_repo.get_latest_by_fund(fid)
                    if latest_analysis:
                        fund_metrics = {
                            "sharpe": float(latest_analysis.sharpe) if latest_analysis.sharpe else None,
                            "max_drawdown": float(latest_analysis.max_drawdown) if latest_analysis.max_drawdown else None,
                            "volatility": float(latest_analysis.volatility) if latest_analysis.volatility else None,
                            "annual_return": float(latest_analysis.annual_return) if latest_analysis.annual_return else None,
                            "win_rate": float(latest_analysis.win_rate) if latest_analysis.win_rate else None,
                        }
                except Exception:
                    pass
                results.append({
                    "fund_code": ar.fund_code,
                    "created": ar.created,
                    "metrics": ar.metrics_count,
                    "errors": ar.errors,
                    "max_risk_severity": ar.max_risk_severity,
                    "fund_metrics": fund_metrics,
                })
                if ar.created:
                    ok += 1
                else:
                    failed += 1
            except Exception as e:
                failed += 1
                logger.warning("Analyze fund %s failed: %s", fund.code, e)
        return {"analyzed": ok, "failed": failed, "details": results}

    async def _fetch_market_snapshot(self) -> list[dict[str, Any]]:
        """获取跟踪指数最新行情。"""
        codes = settings.tracked_indices.split(",")
        snapshot: list[dict[str, Any]] = []
        try:
            from src.core.container import container
            from src.repository.market_repository import MarketIndexRepository
            session = await container._get_session()
            idx_repo = MarketIndexRepository(session)
            for code in codes:
                idx = await idx_repo.get_by_code(code)
                if not idx:
                    continue
                close = None
                change_pct = None
                if idx.description and "|" in idx.description:
                    parts = idx.description.split("|")
                    try:
                        close = float(parts[0]) if parts[0] else None
                    except ValueError:
                        close = None
                    try:
                        change_pct = float(parts[1]) if len(parts) > 1 and parts[1] else None
                    except ValueError:
                        change_pct = None
                snapshot.append({
                    "code": code,
                    "name": idx.name,
                    "close": close,
                    "change_pct": change_pct,
                })
        except Exception as e:
            logger.warning("fetch_market_snapshot: %s", e)
        return snapshot

    async def _enrich_positions(self, positions: list[dict[str, Any]]) -> list[dict[str, Any]]:
        enriched = []
        from src.analysis.sector import SectorAnalyzer
        sector_analyzer = SectorAnalyzer()
        for p in positions:
            fid = p.get("fund_id")
            fund = await self._fund_repo.get(fid) if fid else None
            code = fund.code if fund else ""
            name = fund.name if fund else ""
            sec_result = sector_analyzer._detect_sector(code, name)
            region = sector_analyzer._detect_region(code, name)
            style = sector_analyzer._detect_style(code, name)
            ac = {"有色": "股票", "消费": "股票", "制造": "股票", "量化": "股票",
                  "医药": "股票", "传媒": "股票", "海外成长": "股票", "黄金": "商品"}.get(sec_result, "其他")
            enriched.append({
                "fund_id": fid,
                "fund_code": code,
                "fund_name": name,
                "sector": sec_result,
                "region": region,
                "style": style,
                "asset_class": ac,
                "shares": p.get("shares"),
                "avg_cost": p.get("avg_cost"),
                "total_cost": p.get("total_cost"),
                "current_price": p.get("current_price"),
                "current_value": p.get("current_value"),
                "total_return": p.get("total_return"),
                "return_pct": p.get("return_pct"),
                "today_change": p.get("today_change"),
                "today_change_pct": p.get("today_change_pct"),
                "nav_date": p.get("nav_date"),
                "sector": sec_result,
                "asset_class": ac,
            })
        return enriched

    def _alert_to_dict(self, a: Any) -> dict[str, Any]:
        return {
            "id": getattr(a, "id", None),
            "severity": getattr(a, "severity", "warning"),
            "title": getattr(a, "title", ""),
            "description": getattr(a, "description", ""),
        }

    async def _fetch_news_for_summary(self, positions: list[dict[str, Any]]) -> list[dict[str, str]]:
        """获取今日相关新闻公告供 AI 摘要使用。"""
        from src.core.container import container
        from src.repository.news_repository import NewsRepository
        items: list[dict[str, str]] = []
        try:
            session = await container._get_session()
            news_repo = NewsRepository(session)
            keywords = set()
            for p in positions:
                code = p.get("fund_code", "")
                name = p.get("fund_name", "")
                if code:
                    keywords.add(code)
                if name:
                    for w in ("稀土", "医药", "消费", "科技", "新能源", "黄金", "港股"):
                        if w in name:
                            keywords.add(w)
            for kw in list(keywords)[:5]:
                rows = await news_repo.search(kw, limit=3)
                for row in rows:
                    items.append({"title": row.title or "", "summary": (row.summary or "")[:200]})
        except Exception as e:
            logger.debug("fetch_news_for_summary: %s", e)
        unique: list[dict[str, str]] = []
        seen_titles: set[str] = set()
        for item in items:
            t = item.get("title", "")
            if t and t not in seen_titles:
                seen_titles.add(t)
                unique.append(item)
        return unique[:8]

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
                "macro_data": context.get("macro_data", {}),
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
        news_items = await self._fetch_news_for_summary(positions)
        market_snapshot = await self._fetch_market_snapshot()
        try:
            ai_summary = await self._summary_agent.summarize(
                portfolio_name="默认组合",
                summary=summary,
                positions=positions,
                suggestions=suggestions,
                optimization=optimization,
                alerts=alerts_data,
                period_label=period_label,
                news_items=news_items,
            )
        except Exception as e:
            logger.warning("Summary agent failed: %s", e)
            ai_summary = ""
        period_returns = await self._compute_period_returns(positions, user_id)
        agent_result = await self._run_agents({
            "positions": positions,
            "portfolio": summary,
            "position": position_result,
            "suggestions": suggestions,
            "optimization": optimization,
            "alerts": alerts_data,
        })
        news_references = self._extract_news_references(agent_result)
        macro_indicators = self._build_macro_indicators({})
        actionable_suggestions = self._build_actionable_suggestions(positions, suggestions, summary, position_result)
        tomorrow_outlook = self._build_tomorrow_outlook(agent_result)
        advice_stats = await self._get_advice_stats()

        html, text = render_daily_email(
            portfolio_name="默认组合",
            summary=summary,
            positions=positions,
            suggestions=suggestions,
            optimization=optimization,
            alerts=alerts_data,
            ai_summary=ai_summary,
            period_label=period_label,
            position_analysis=position_result,
            market_snapshot=market_snapshot,
            period_returns=period_returns,
            news_references=news_references,
            macro_indicators=macro_indicators,
            advice_stats=advice_stats,
            actionable_suggestions=actionable_suggestions,
            tomorrow_outlook=tomorrow_outlook,
        )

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
            "market_snapshot": market_snapshot,
            "period_returns": period_returns,
            "news_references": news_references,
            "macro_indicators": macro_indicators,
            "advice_stats": advice_stats,
            "actionable_suggestions": actionable_suggestions,
            "tomorrow_outlook": tomorrow_outlook,
        }

    async def _compute_period_returns(self, positions: list[dict[str, Any]], user_id: int) -> dict[str, Any]:
        """Compute today/this week/this month portfolio returns."""
        from datetime import date, timedelta
        today = date.today()

        # Get NAV data for positions
        codes = [p.get("fund_code", "") for p in positions if p.get("fund_code")]
        daily_ret_series = await self._tracker.compute_portfolio_daily_returns(
            self._trading_engine, self._nav_repo, user_id, days=30,
        )

        result: dict[str, Any] = {}
        if daily_ret_series:
            result["today"] = daily_ret_series[-1] if len(daily_ret_series) >= 1 else 0
            # This week: last 5 trading days
            week_returns = daily_ret_series[-5:]
            result["this_week"] = (1 + sum(week_returns)) - 1 if week_returns else 0
            # This month: last 22 trading days
            month_returns = daily_ret_series[-22:]
            result["this_month"] = (1 + sum(month_returns)) - 1 if month_returns else 0
        else:
            result["today"] = 0
            result["this_week"] = 0
            result["this_month"] = 0
        return result

    def _extract_news_references(self, agent_result: dict[str, Any]) -> list[dict[str, str]]:
        """Extract news titles and sources from agent pipeline results."""
        refs: list[dict[str, str]] = []
        try:
            news_data = agent_result.get("results", {}).get("news", {})
            if not news_data:
                # Try from agents step
                agents = agent_result.get("results", {}) or {}
                for k, v in agents.items():
                    if k == "news" and isinstance(v, dict):
                        news_data = v
                        break
            if not news_data and isinstance(agent_result, dict):
                news_data = agent_result.get("news", agent_result)
            relevant = news_data if isinstance(news_data, list) else news_data.get("relevant_news", [])
            for n in relevant[:3]:
                if isinstance(n, dict):
                    refs.append({
                        "title": n.get("title", n.get("summary_30words", "")),
                        "source": n.get("source", n.get("sentiment", "未知")),
                    })
        except Exception:
            logger.debug("Failed to extract news references", exc_info=True)
        return refs

    def _build_macro_indicators(self, macro_data: dict[str, Any]) -> list[dict[str, Any]]:
        """Build a compact list of 3-5 key macro indicators with values."""
        indicators: list[dict[str, Any]] = []
        try:
            if not macro_data or macro_data.get("error"):
                return indicators

            def _add(name: str, key: str, fmt: str = "num", period: str = ""):
                val = macro_data.get(key)
                if val is not None:
                    formatted = f"{float(val):.2f}%" if fmt == "pct" else f"{float(val):.2f}"
                    indicators.append({"name": name, "value": formatted, "period": period, "change": None})

            _add("CPI", "cpi", "pct", "最新")
            _add("PPI", "ppi", "pct", "最新")
            _add("制造业PMI", "pmi", "num", "最新")
            _add("GDP同比", "gdp_yoy", "pct", "最新")
            _add("M2同比", "m2_yoy", "pct", "最新")
            _add("LPR 1Y", "lpr_1y", "pct", "最新")
            _add("LPR 5Y", "lpr_5y", "pct", "最新")
            _add("美元指数", "usd_index", "num", "最新")
            _add("黄金价格", "gold_price", "num", "最新")
            _add("WTI原油", "oil_price", "num", "最新")
        except Exception:
            logger.debug("Failed to build macro indicators", exc_info=True)
        return indicators

    def _build_actionable_suggestions(
        self,
        positions: list[dict[str, Any]],
        suggestions: list[dict[str, Any]],
        summary: dict[str, Any],
        position_analysis: dict[str, Any],
    ) -> list[dict[str, Any]]:
        """Build per-fund actionable suggestions with trigger conditions.
        
        Output format: [{fund_code, fund_name, action, reason, trigger_condition, impact}]
        Actions: 继续持有 / 暂停加仓 / 减仓
        """
        result: list[dict[str, Any]] = []

        # Build a map of fund_code -> weight
        weight_map: dict[str, float] = {}
        for d in (position_analysis or {}).get("deviations", []):
            code = d.get("fund_code", "")
            w = d.get("weight_pct", 0)
            if code:
                weight_map[code] = w

        for p in positions:
            code = p.get("fund_code", "")
            name = p.get("fund_name", "")
            ret = p.get("return_pct", 0)
            weight = weight_map.get(code, 0)
            sharpe = p.get("sharpe")
            max_dd = p.get("max_drawdown")

            triggers: list[str] = []
            actions: list[str] = []
            reasons: list[str] = []

            # Rule 1: weight > 30% -> suggest 暂停加仓
            if weight > 30:
                actions.append("暂停加仓")
                triggers.append(f"仓位已达 {weight:.1f}%，超过 30% 上限")
                reasons.append(f"{code} 当前仓位 {weight:.1f}%，超过设定上限")

            # Rule 2: weight < 5% and sharpe > 1 -> suggest 可逢低加仓
            if weight < 5 and sharpe is not None and sharpe > 1:
                actions.append("可逢低加仓")
                triggers.append(f"仓位 {weight:.1f}%，Sharpe {sharpe:.2f} > 1，风险调整后收益良好")
                reasons.append(f"{code} 仓位偏低 ({weight:.1f}%) 且 Sharpe ({sharpe:.2f}) 优秀")

            # Rule 3: return < -10% -> suggest 减仓
            if ret is not None and ret < -10:
                actions.append("减仓")
                triggers.append(f"累计收益 {ret:.1f}%，亏损超过 10%")
                reasons.append(f"{code} 亏损已达 {ret:.1f}%，建议止损减仓")

            # Rule 4: sharpe < 0 -> suggest 关注/减仓
            if sharpe is not None and sharpe < 0:
                actions.append("减仓")
                triggers.append(f"Sharpe {sharpe:.2f} 为负，风险调整后收益不佳")
                reasons.append(f"{code} Sharpe {sharpe:.2f} < 0，建议减仓")

            # Fallback: hold
            if not actions:
                actions.append("继续持有")
                triggers.append("各项指标在正常范围内")
                reasons.append(f"{code} 当前表现稳定")

            action = " / ".join(actions)
            result.append({
                "fund_code": code,
                "fund_name": name,
                "action": action,
                "reason": "; ".join(reasons),
                "trigger_condition": "; ".join(triggers),
                "impact": "",
            })

        # Also check if any suggestions from SuggestionEngine should be translated
        for sug in (suggestions or []):
            if sug.get("priority") in ("high",):
                title = sug.get("title", "")
                desc = sug.get("description", "")
                action_text = sug.get("action", "")
                evidence_list = sug.get("evidence", [])
                evidence_str = "; ".join(evidence_list) if evidence_list else ""
                result.append({
                    "fund_code": "组合级",
                    "fund_name": title,
                    "action": action_text,
                    "reason": desc,
                    "trigger_condition": evidence_str,
                    "impact": sug.get("impact_estimate", ""),
                })

        return result

    def _build_tomorrow_outlook(self, agent_result: dict[str, Any]) -> dict[str, Any]:
        """Build tomorrow outlook from market agent output.
        
        Returns directional judgment (偏多/中性/偏空) + focus factors.
        No precise probability percentages.
        """
        direction = "中性"
        factors: list[str] = []

        try:
            # Try to get market agent result
            results = agent_result.get("results", {})
            market_data = None
            if isinstance(results, dict):
                market_data = results.get("market", None)

            if not market_data and isinstance(agent_result, dict):
                market_data = agent_result.get("market", agent_result)

            if isinstance(market_data, dict):
                regime = market_data.get("regime", market_data.get("market_regime", ""))
                trend = market_data.get("trend", "")
                momentum = market_data.get("momentum", "")
                risk_signals = market_data.get("risk_signals", [])

                # Determine direction
                if regime in ("bull", "bullish") or trend == "bullish":
                    direction = "偏多"
                elif regime in ("bear", "bearish") or trend == "bearish":
                    direction = "偏空"
                elif regime in ("volatile",):
                    direction = "中性（波动较大）"

                # Focus factors
                sectors = market_data.get("leading_sectors", [])
                if sectors:
                    factors.append(f"领涨板块：{'、'.join(sectors[:3])}")
                lagging = market_data.get("lagging_sectors", [])
                if lagging:
                    factors.append(f"滞涨板块：{'、'.join(lagging[:3])}")
                if risk_signals:
                    for sig in risk_signals[:2]:
                        factors.append(f"风险信号：{sig}")
                if momentum:
                    factors.append(f"市场动量：{momentum}")

            # Always add standard focus factors
            factors.append("恒生指数/恒生科技指数")
            factors.append("美股纳斯达克/标普500期货")
            factors.append("人民币汇率走势")
            factors.append("北向资金流向")
        except Exception:
            logger.debug("Failed to build tomorrow outlook", exc_info=True)
            factors = ["恒生创新药指数", "美股纳斯达克", "人民币汇率"]

        return {"direction": direction, "factors": factors[:5]}

    async def _get_advice_stats(self) -> dict[str, Any] | None:
        """Get advice stats for email footer."""
        try:
            from src.repository.advice_repository import RebalanceAdviceRepository
            from src.services.decision_log import DecisionLogService
            repo = RebalanceAdviceRepository(self._nav_repo._session)
            svc = DecisionLogService(repo)
            stats = await svc.get_stats(days=30)
            return stats.to_dict()
        except Exception as e:
            logger.debug("Failed to get advice stats: %s", e)
            return None

    async def _check_manager_changes(
        self,
        positions: list[dict[str, Any]],
        user_id: int,
    ) -> list[Any]:
        """Check for fund manager changes and create risk alerts."""
        from src.analysis.manager_detector import ManagerChangeDetector

        detector = ManagerChangeDetector()
        fund_codes = [p.get("fund_code", "") for p in positions if p.get("fund_code")]
        if not fund_codes:
            logger.info("Manager change check: no fund codes to check (empty positions)")
            return []

        known_managers: dict[str, str] = {}
        for p in positions:
            fid = p.get("fund_id")
            if fid:
                fund = await self._fund_repo.get(fid)
                known_managers[p["fund_code"]] = fund.manager or "未知" if fund else "未知"

        logger.info("Manager change check: scanning %d funds (%s)...",
                     len(fund_codes), ", ".join(fund_codes[:5]))
        changes = await detector.scan_all_holdings(fund_codes, known_managers)

        if changes:
            try:
                for c in changes:
                    alert = RiskAlert(
                        user_id=user_id,
                        alert_type="manager_change",
                        severity="warning",
                        title=f"基金经理变更: {c.fund_code}",
                        description=(
                            f"基金 {c.fund_code} 基金经理变动"
                            f"（{' → '.join(filter(None, [c.old_manager, c.new_manager]))}）"
                            f"，建议关注基金后续表现和投资风格变化。"
                        ),
                        related_funds=c.fund_code,
                    )
                    await self._risk_alert_repo.add(alert)
                logger.info(
                    "Manager change check: %d change(s) detected for user %d, alerts created",
                    len(changes), user_id,
                )
            except Exception as e:
                logger.warning("Failed to create manager change alerts: %s", e)
        else:
            logger.info("Manager change check: scanned %d funds, NO changes detected (confirmed clean)",
                         len(fund_codes))

        return changes