from __future__ import annotations

import math
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import Enum
from typing import Any


class AnalysisPeriod(str, Enum):
    WEEK = "1w"
    MONTH = "1m"
    QUARTER = "3m"
    HALF_YEAR = "6m"
    YEAR = "1y"
    THREE_YEAR = "3y"
    FIVE_YEAR = "5y"
    MAX = "max"

    def days(self) -> int:
        mapping = {
            "1w": 7, "1m": 30, "3m": 90, "6m": 180,
            "1y": 365, "3y": 1095, "5y": 1825, "max": 99999,
        }
        return mapping[self.value]


@dataclass
class FundNavSlice:
    nav_dates: list[date]
    unit_navs: list[Decimal]
    daily_returns: list[Decimal | None]
    fund_id: int
    fund_code: str
    fund_name: str = ""

    def __post_init__(self) -> None:
        if not (len(self.nav_dates) == len(self.unit_navs) == len(self.daily_returns)):
            raise ValueError("nav_dates, unit_navs, daily_returns must have same length")

    @property
    def size(self) -> int:
        return len(self.nav_dates)

    @property
    def first_date(self) -> date | None:
        return self.nav_dates[0] if self.nav_dates else None

    @property
    def last_date(self) -> date | None:
        return self.nav_dates[-1] if self.nav_dates else None

    def as_prices(self) -> list[float]:
        return [float(n) for n in self.unit_navs]

    def as_returns(self) -> list[float]:
        return [float(r) if r is not None else 0.0 for r in self.daily_returns]

    def slice_by_period(self, period: AnalysisPeriod) -> FundNavSlice:
        if period == AnalysisPeriod.MAX:
            return self
        max_days = period.days()
        cutoff = self.last_date
        if cutoff:
            import datetime
            cutoff = cutoff - datetime.timedelta(days=max_days)
            idx = 0
            for i, d in enumerate(self.nav_dates):
                if d >= cutoff:
                    idx = i
                    break
            return FundNavSlice(
                nav_dates=self.nav_dates[idx:],
                unit_navs=self.unit_navs[idx:],
                daily_returns=self.daily_returns[idx:],
                fund_id=self.fund_id,
                fund_code=self.fund_code,
                fund_name=self.fund_name,
            )
        return self


@dataclass
class AnalyzerResult:
    fund_id: int
    fund_code: str
    period: AnalysisPeriod
    metrics: dict[str, Any]

    def get(self, key: str, default: Any = None) -> Any:
        return self.metrics.get(key, default)


class Analyzer(ABC):
    name: str = "base"

    @abstractmethod
    async def analyze(self, nav_slice: FundNavSlice, period: AnalysisPeriod) -> AnalyzerResult:
        ...


def _decimal(value: float | None, places: int = 4) -> Decimal | None:
    if value is None or (isinstance(value, float) and (math.isnan(value) or math.isinf(value))):
        return None
    return Decimal(str(round(value, places)))


def _safe_div(a: float, b: float, default: float = 0.0) -> float:
    if b == 0 or b is None:
        return default
    return a / b
