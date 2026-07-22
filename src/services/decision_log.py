from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import func, select

from src.models.advice import RebalanceAdvice
from src.repository.advice_repository import RebalanceAdviceRepository

logger = logging.getLogger(__name__)


@dataclass
class DecisionStats:
    total_advice: int = 0
    executed_count: int = 0
    skipped_count: int = 0
    correct_count: int = 0
    incorrect_count: int = 0
    neutral_count: int = 0
    overall_accuracy: float = 0.0

    # Breakdown by execution status
    executed_correct: int = 0
    executed_incorrect: int = 0
    executed_accuracy: float = 0.0

    skipped_correct: int = 0
    skipped_incorrect: int = 0
    skipped_accuracy: float = 0.0

    period_days: int = 90
    generated_at: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "total_advice": self.total_advice,
            "executed_count": self.executed_count,
            "skipped_count": self.skipped_count,
            "correct_count": self.correct_count,
            "incorrect_count": self.incorrect_count,
            "neutral_count": self.neutral_count,
            "overall_accuracy": round(self.overall_accuracy, 4),
            "executed": {
                "count": self.executed_count,
                "correct": self.executed_correct,
                "incorrect": self.executed_incorrect,
                "accuracy": round(self.executed_accuracy, 4),
            },
            "skipped": {
                "count": self.skipped_count,
                "correct": self.skipped_correct,
                "incorrect": self.skipped_incorrect,
                "accuracy": round(self.skipped_accuracy, 4),
            },
            "period_days": self.period_days,
            "note": (
                "executed_accuracy > 50% 表示 AI 建议被采纳时更可能正确；"
                "skipped_correct 高表示 AI 建议不被采纳时也正确（用户可能错过了机会）"
            ),
        }


class DecisionLogService:
    """Track AI advice accuracy and user decision outcomes."""

    def __init__(self, advice_repo: RebalanceAdviceRepository) -> None:
        self._repo = advice_repo

    async def get_stats(self, days: int = 90) -> DecisionStats:
        """Compute AI advice accuracy statistics over the given period."""
        cutoff = datetime.now() - timedelta(days=days)

        result = await self._repo._session.execute(
            select(RebalanceAdvice).where(
                RebalanceAdvice.outcome_evaluated == True,
                RebalanceAdvice.created_at >= cutoff,
            )
        )
        records = list(result.scalars().all())

        stats = DecisionStats(period_days=days, generated_at=datetime.now().isoformat())
        stats.total_advice = len(records)

        for r in records:
            verdict = r.outcome_verdict or "pending"
            executed = r.status == "executed"

            if executed:
                stats.executed_count += 1
                if verdict == "correct":
                    stats.executed_correct += 1
                    stats.correct_count += 1
                elif verdict == "incorrect":
                    stats.executed_incorrect += 1
                    stats.incorrect_count += 1
                else:
                    stats.neutral_count += 1
            else:
                stats.skipped_count += 1
                if verdict == "correct":
                    stats.skipped_correct += 1
                    stats.correct_count += 1
                elif verdict == "incorrect":
                    stats.skipped_incorrect += 1
                    stats.incorrect_count += 1
                else:
                    stats.neutral_count += 1

        evaluated = stats.correct_count + stats.incorrect_count
        if evaluated > 0:
            stats.overall_accuracy = stats.correct_count / evaluated
        exec_eval = stats.executed_correct + stats.executed_incorrect
        if exec_eval > 0:
            stats.executed_accuracy = stats.executed_correct / exec_eval
        skip_eval = stats.skipped_correct + stats.skipped_incorrect
        if skip_eval > 0:
            stats.skipped_accuracy = stats.skipped_correct / skip_eval

        return stats

    async def get_detailed_log(
        self, days: int = 90, limit: int = 100
    ) -> list[dict[str, Any]]:
        """Get detailed decision log entries."""
        cutoff = datetime.now() - timedelta(days=days)

        result = await self._repo._session.execute(
            select(RebalanceAdvice)
            .where(RebalanceAdvice.created_at >= cutoff)
            .order_by(RebalanceAdvice.created_at.desc())
            .limit(limit)
        )
        records = list(result.scalars().all())

        entries = []
        for r in records:
            entries.append({
                "id": r.id,
                "advice_type": r.advice_type,
                "direction": r.direction,
                "fund_code": r.fund_code,
                "fund_name": r.fund_name,
                "confidence": float(r.confidence) if r.confidence else 0,
                "status": r.status,
                "verdict": r.outcome_verdict,
                "nav_at_gen": float(r.nav_at_generation) if r.nav_at_generation else None,
                "nav_current": float(r.nav_current) if r.nav_current else None,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            })
        return entries

    async def get_trend(self, days: int = 365) -> dict[str, Any]:
        """Get accuracy trend over time (by month)."""
        cutoff = datetime.now() - timedelta(days=days)

        result = await self._repo._session.execute(
            select(RebalanceAdvice).where(
                RebalanceAdvice.outcome_evaluated == True,
                RebalanceAdvice.created_at >= cutoff,
            ).order_by(RebalanceAdvice.created_at.asc())
        )
        records = list(result.scalars().all())

        monthly: dict[str, dict[str, int]] = {}
        for r in records:
            month_key = r.created_at.strftime("%Y-%m") if r.created_at else "unknown"
            if month_key not in monthly:
                monthly[month_key] = {"total": 0, "correct": 0, "incorrect": 0}
            monthly[month_key]["total"] += 1
            if r.outcome_verdict == "correct":
                monthly[month_key]["correct"] += 1
            elif r.outcome_verdict == "incorrect":
                monthly[month_key]["incorrect"] += 1

        trend = []
        for month_key in sorted(monthly.keys()):
            m = monthly[month_key]
            evaluated = m["correct"] + m["incorrect"]
            accuracy = m["correct"] / evaluated if evaluated > 0 else 0
            trend.append({
                "month": month_key,
                "total": m["total"],
                "correct": m["correct"],
                "incorrect": m["incorrect"],
                "accuracy": round(accuracy, 4),
            })

        return {
            "trend": trend,
            "period_days": days,
            "total_records": len(records),
        }
