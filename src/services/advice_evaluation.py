from __future__ import annotations

import logging
from decimal import Decimal

from sqlalchemy import select

from src.core.config import settings
from src.models.fund import Fund
from src.repository.advice_repository import RebalanceAdviceRepository
from src.repository.nav_repository import NavHistoryRepository

logger = logging.getLogger(__name__)

NOISE = Decimal(str(settings.advice_noise_threshold))


def evaluate_advice(
    direction: str,
    nav_at_gen: Decimal,
    nav_current: Decimal,
    was_executed: bool,
) -> str:
    """Evaluate a single advice record.
    Returns one of: correct / incorrect / neutral / pending.
    """
    if direction == "hold":
        return "neutral"

    if nav_at_gen <= 0:
        return "neutral"

    change = (nav_current - nav_at_gen) / nav_at_gen

    if abs(change) < NOISE:
        return "neutral"

    direction = direction.lower()
    if direction in ("buy", "add"):
        if was_executed:
            return "correct" if change > 0 else "incorrect"
        else:
            return "incorrect" if change > 0 else "correct"

    if direction in ("sell", "reduce"):
        if was_executed:
            return "correct" if change < 0 else "incorrect"
        else:
            return "incorrect" if change < 0 else "correct"

    return "neutral"


async def run_advice_evaluation(
    advice_repo: RebalanceAdviceRepository,
    nav_repo: NavHistoryRepository,
) -> dict[str, int]:
    """Evaluate all unevaluated advice records older than ADVICE_EVALUATION_DAYS."""
    days = settings.advice_evaluation_days
    records = await advice_repo.list_unevaluated(days=days)

    if not records:
        logger.info("No unevaluated advice records older than %d days", days)
        return {"evaluated": 0, "total": 0}

    updates: list[dict] = []
    for rec in records:
        fid = None
        if rec.fund_code:
            result = await nav_repo._session.execute(
                select(Fund).where(Fund.code == rec.fund_code)
            )
            fund = result.scalar_one_or_none()
            if fund:
                fid = fund.id

        nav = None
        if fid:
            nav = await nav_repo.get_latest_nav(fid)

        nav_current = nav.unit_nav if nav else None
        if nav_current is None:
            continue

        direction = rec.direction or "hold"
        was_executed = rec.status == "executed"
        verdict = evaluate_advice(
            direction=direction,
            nav_at_gen=rec.nav_at_generation,
            nav_current=nav_current,
            was_executed=was_executed,
        )
        updates.append({
            "id": rec.id,
            "outcome_evaluated": True,
            "outcome_verdict": verdict,
            "nav_current": nav_current,
        })

    count = await advice_repo.bulk_update_outcomes(updates)
    logger.info("Evaluated %d advice records", count)
    return {"evaluated": count, "total": len(records)}
