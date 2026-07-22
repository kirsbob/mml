from __future__ import annotations

import asyncio
import logging
from datetime import datetime

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from src.core.config import settings
from src.core.container import container

logger = logging.getLogger(__name__)

scheduler = AsyncIOScheduler()


def _hm(time_str: str) -> dict[str, int]:
    h, m = str(time_str).split(":")
    return {"hour": int(h), "minute": int(m)}


async def morning_pipeline_task() -> None:
    """盘前分析 + 邮件"""
    try:
        pipeline = await container.get_pipeline_service()
        await pipeline.run(
            collect_navs=settings.pipeline_collect_navs,
            send_email=settings.pipeline_send_email,
        )
        logger.info("Morning pipeline completed")
    except Exception:
        logger.exception("Morning pipeline failed")


async def midday_pipeline_task() -> None:
    """尾盘建议 + 邮件 + 14:50 实时估值"""
    try:
        pipeline = await container.get_pipeline_service()
        await pipeline.run(collect_navs=False, send_email=settings.pipeline_send_email)

        # 14:50 Tail Market Valuation
        try:
            from src.trading.tail_market_pipeline import run_tail_market_valuation
            report = await asyncio.to_thread(run_tail_market_valuation)
            logger.info(
                "Tail market valuation: total=%.2f PnL=%.2f alerts=%d",
                report.get("total_value", 0),
                report.get("total_estimated_pnl", 0),
                report.get("alert_count", 0),
            )
            # Send to Telegram if configured
            try:
                from src.notification.channels import broadcast
                alerts = report.get("alerts", [])
                if alerts:
                    body = "\n".join(
                        f"{a['fund_code']} {a['fund_name']}: {a['action']} ({a['action_reason']})"
                        for a in alerts[:5]
                    )
                    await broadcast(
                        title=f"[FundPilot 14:50] 尾盘估值 PnL={report['total_estimated_pnl']:+.2f}",
                        body=body,
                    )
            except Exception:
                logger.debug("Broadcast skipped")
        except Exception:
            logger.exception("Tail market valuation failed")

        logger.info("Midday pipeline completed")
    except Exception:
        logger.exception("Midday pipeline failed")


async def evening_pipeline_task() -> None:
    """每日复盘 + 日报生成 + 邮件"""
    try:
        pipeline = await container.get_pipeline_service()
        await pipeline.run(collect_navs=False, send_email=settings.pipeline_send_email)

        # generate daily report for portfolio 1
        try:
            generator = await container.get_report_generator()
            await generator.generate_daily_report(settings.pipeline_user_id, 1)
        except Exception:
            logger.exception("Daily report generation failed")

        logger.info("Evening pipeline completed")
    except Exception:
        logger.exception("Evening pipeline failed")


async def collect_task() -> None:
    """06:00 数据采集"""
    try:
        pipeline = await container.get_pipeline_service()
        await pipeline.run(collect_navs=True, send_email=False)
        logger.info("Collect pipeline completed")
    except Exception:
        logger.exception("Collect pipeline failed")


async def weekly_report_task() -> None:
    """每周报告"""
    try:
        generator = await container.get_report_generator()
        report = await generator.generate_weekly_report(settings.pipeline_user_id, 1)
        logger.info("Weekly report generated id=%s", report.id)
    except Exception:
        logger.exception("Weekly report generation failed")


async def monthly_report_task() -> None:
    """每月报告"""
    try:
        generator = await container.get_report_generator()
        report = await generator.generate_monthly_report(settings.pipeline_user_id, 1)
        logger.info("Monthly report generated id=%s", report.id)
    except Exception:
        logger.exception("Monthly report generation failed")


async def daily_trade_instruction_task() -> None:
    """14:50 每日交易指令生成"""
    try:
        broker = await container.get_manual_broker()
        instructions = await broker.save_daily_instructions(user_id=1)
        logger.info("Generated %d trade instructions for 14:50 signal", len(instructions))
    except Exception:
        logger.exception("Failed to generate daily trade instructions")


async def weekly_optimization_task() -> None:
    """每周日自动优化参数"""
    try:
        trading_engine = await container.get_trading_engine()
        nav_repo = await container.get_nav_repo()
        tracker = await container.get_performance_tracker()
        engine = await container.get_suggestion_engine()
        daily_returns = await tracker.compute_portfolio_daily_returns(
            trading_engine, nav_repo, user_id=1, days=90,
        )
        suggestions = await engine.generate_suggestions(
            daily_returns=daily_returns,
            trade_returns=None,
        )
        logger.info("Generated %d optimization suggestions", len(suggestions))
    except Exception:
        logger.exception("Failed to run weekly optimization")


async def match_pending_orders_task() -> None:
    """匹配限价挂单: 净值更新后检查可成交订单。"""
    try:
        trading_engine = await container.get_trading_engine()
        filled = await trading_engine.match_pending_orders()
        if filled:
            logger.info("Matched %d pending limit orders: %s", len(filled), filled)
    except Exception:
        logger.exception("Failed to match pending orders")


async def evaluate_advice_task() -> None:
    """每日评估过期的 AI 建议结果。"""
    try:
        from src.services.advice_evaluation import run_advice_evaluation
        result = await run_advice_evaluation(
            advice_repo=await container.get_rebalance_advice_repo(),
            nav_repo=await container.get_nav_repo(),
        )
        logger.info("Advice evaluation result: %s", result)
    except Exception:
        logger.exception("Failed to evaluate advice")


def setup_scheduler() -> None:
    """配置定时任务"""
    # 06:00 采集
    scheduler.add_job(
        collect_task, "cron", id="collect",
        replace_existing=True, coalesce=True, max_instances=1, **_hm(settings.pipeline_collect_time),
    )
    # 09:00 盘前
    scheduler.add_job(
        morning_pipeline_task, "cron", id="morning_pipeline",
        replace_existing=True, **_hm(settings.pipeline_morning_time),
    )
    # 14:50 尾盘（与交易指令同点）
    scheduler.add_job(
        midday_pipeline_task, "cron", id="midday_pipeline",
        replace_existing=True, **_hm(settings.pipeline_midday_time),
    )
    # 14:50 交易指令
    scheduler.add_job(
        daily_trade_instruction_task, "cron", id="daily_trade_instruction",
        replace_existing=True, **_hm(settings.pipeline_midday_time),
    )
    # 20:00 复盘 + 日报
    scheduler.add_job(
        evening_pipeline_task, "cron", id="evening_pipeline",
        replace_existing=True, **_hm(settings.pipeline_evening_time),
    )
    # 周报
    scheduler.add_job(
        weekly_report_task, "cron", id="weekly_report",
        replace_existing=True, coalesce=True, max_instances=1, day_of_week=settings.weekly_report_day,
        hour=settings.daily_report_hour, minute=30,
    )
    # 月报
    scheduler.add_job(
        monthly_report_task, "cron", id="monthly_report",
        replace_existing=True, coalesce=True, max_instances=1, day=settings.monthly_report_day, hour=settings.daily_report_hour,
    )
    # 周日自动优化 (默认 03:00)
    scheduler.add_job(
        weekly_optimization_task, "cron", id="weekly_optimization",
        replace_existing=True, day_of_week="sun", **_hm(settings.pipeline_optimization_time),
    )
    # 限价单匹配（跟随采集任务后执行）
    scheduler.add_job(
        match_pending_orders_task, "cron", id="match_pending_orders",
        replace_existing=True, coalesce=True, max_instances=1, **_hm(settings.pipeline_collect_time),
    )
    # 建议结果评估（默认 22:00）
    scheduler.add_job(
        evaluate_advice_task, "cron", id="evaluate_advice",
        replace_existing=True, **_hm(settings.pipeline_evaluation_time),
    )
    logger.info(
        "Scheduler configured: collect=%s morning=%s midday=%s evening=%s",
        settings.pipeline_collect_time, settings.pipeline_morning_time,
        settings.pipeline_midday_time, settings.pipeline_evening_time,
    )


def start_scheduler() -> bool:
    if not settings.scheduler_enabled:
        logger.info("Scheduler disabled (SCHEDULER_ENABLED=false)")
        return False
    setup_scheduler()
    scheduler.start()
    logger.info("Scheduler started: %d jobs", len(scheduler.get_jobs()))
    return True


def shutdown_scheduler() -> None:
    if scheduler.running:
        scheduler.shutdown(wait=False)