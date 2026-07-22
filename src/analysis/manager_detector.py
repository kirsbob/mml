from __future__ import annotations

import asyncio
import importlib
import logging
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any

logger = logging.getLogger(__name__)


@dataclass
class ManagerInfo:
    name: str
    fund_code: str
    start_date: date | None = None
    end_date: date | None = None
    tenure_days: int = 0
    historical_returns: list[dict[str, Any]] = field(default_factory=list)
    managed_funds_count: int = 0
    is_current: bool = True


@dataclass
class ManagerChange:
    fund_code: str
    fund_name: str
    old_manager: str | None
    new_manager: str
    change_date: date | None
    severity: str = "warning"


class ManagerChangeDetector:
    """Detect fund manager changes using AKShare data."""

    name = "manager_detector"

    async def check_manager_change(self, fund_code: str, known_manager: str | None = None) -> list[ManagerChange]:
        changes: list[ManagerChange] = []
        try:
            current = await self._fetch_current_manager(fund_code)
            if current is None:
                return changes

            if known_manager and known_manager != current.name and known_manager != "未知":
                changes.append(ManagerChange(
                    fund_code=fund_code,
                    fund_name="",
                    old_manager=known_manager,
                    new_manager=current.name,
                    change_date=current.start_date,
                    severity="warning",
                ))
            elif not known_manager or known_manager == "未知":
                pass
        except Exception as e:
            logger.warning("Manager check failed for %s: %s", fund_code, e)
        return changes

    async def fetch_manager_history(self, fund_code: str) -> list[ManagerInfo]:
        """Fetch all historical managers for a fund."""
        managers: list[ManagerInfo] = []
        try:
            ak = importlib.import_module("akshare")
            df = await asyncio.to_thread(ak.fund_manager, fund=fund_code)
            if df is None or df.empty:
                return managers

            for _, row in df.iterrows():
                name = str(row.get("姓名", row.get("基金经理姓名", "")))
                if not name:
                    continue
                start = _parse_date(row.get("起始日期") or row.get("任职日期"))
                end = _parse_date(row.get("离任日期") or row.get("离任日期"))

                managers.append(ManagerInfo(
                    name=name,
                    fund_code=fund_code,
                    start_date=start,
                    end_date=end,
                    is_current=end is None,
                ))
        except Exception as e:
            logger.warning("Manager history fetch failed for %s: %s", fund_code, e)
        return managers

    async def _fetch_current_manager(self, fund_code: str) -> ManagerInfo | None:
        managers = await self.fetch_manager_history(fund_code)
        current = [m for m in managers if m.is_current]
        return current[0] if current else (managers[-1] if managers else None)

    async def scan_all_holdings(
        self,
        fund_codes: list[str],
        known_managers: dict[str, str] | None = None,
    ) -> list[ManagerChange]:
        """Scan multiple funds for manager changes."""
        known = known_managers or {}
        changes: list[ManagerChange] = []
        scanned_count = 0
        error_count = 0

        sem = asyncio.Semaphore(3)

        async def _scan_one(code: str):
            nonlocal scanned_count, error_count
            async with sem:
                try:
                    fund_changes = await self.check_manager_change(code, known.get(code))
                    scanned_count += 1
                    if fund_changes:
                        changes.extend(fund_changes)
                        logger.info(
                            "Manager CHANGE detected for %s: %s -> %s",
                            code,
                            fund_changes[0].old_manager,
                            fund_changes[0].new_manager,
                        )
                except Exception as e:
                    error_count += 1
                    logger.warning("Manager scan failed for %s: %s", code, e)

        await asyncio.gather(*[_scan_one(c) for c in fund_codes])

        logger.info(
            "Manager scan summary: scanned=%d, no_changes=%d, errors=%d, total_changes=%d",
            scanned_count, scanned_count - len(changes) - error_count, error_count, len(changes),
        )
        return changes


def _parse_date(value: Any) -> date | None:
    import pandas as pd
    from datetime import datetime as dt

    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    if isinstance(value, date):
        return value
    if isinstance(value, dt):
        return value.date()
    val_str = str(value).strip()
    for fmt in ("%Y%m%d", "%Y-%m-%d", "%Y/%m/%d", "%Y年%m月%d日"):
        try:
            return dt.strptime(val_str[:10], fmt).date()
        except ValueError:
            continue
    return None
