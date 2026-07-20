from __future__ import annotations

import math
from datetime import date, timedelta
from decimal import Decimal

import pytest

from src.analysis.base import AnalysisPeriod, FundNavSlice, _decimal


def _make_slice(prices: list[float], code: str = "110011") -> FundNavSlice:
    today = date.today()
    return FundNavSlice(
        nav_dates=[today - timedelta(days=len(prices) - i - 1) for i in range(len(prices))],
        unit_navs=[Decimal(str(p)) for p in prices],
        daily_returns=[None] * len(prices),
        fund_id=1,
        fund_code=code,
    )


def test_post_init_mismatched_lengths() -> None:
    today = date.today()
    with pytest.raises(ValueError, match="must have same length"):
        FundNavSlice(
            nav_dates=[today],
            unit_navs=[Decimal("1.0"), Decimal("2.0")],
            daily_returns=[None],
            fund_id=1,
            fund_code="110011",
        )


def test_first_date_empty() -> None:
    sl = FundNavSlice(nav_dates=[], unit_navs=[], daily_returns=[], fund_id=1, fund_code="110011")
    assert sl.first_date is None


def test_last_date_empty() -> None:
    sl = FundNavSlice(nav_dates=[], unit_navs=[], daily_returns=[], fund_id=1, fund_code="110011")
    assert sl.last_date is None


def test_slice_by_period_truncates() -> None:
    prices = [1.0] * 200
    sl = _make_slice(prices)
    sliced = sl.slice_by_period(AnalysisPeriod.MONTH)
    assert sliced.size < 200
    assert sliced.fund_id == sl.fund_id


def test_slice_by_period_max() -> None:
    prices = [1.0] * 50
    sl = _make_slice(prices)
    sliced = sl.slice_by_period(AnalysisPeriod.MAX)
    assert sliced.size == 50


def test_slice_by_period_no_cutoff() -> None:
    sl = FundNavSlice(nav_dates=[], unit_navs=[], daily_returns=[], fund_id=1, fund_code="110011")
    sliced = sl.slice_by_period(AnalysisPeriod.YEAR)
    assert sliced.size == 0


def test_decimal_nan() -> None:
    assert _decimal(float("nan")) is None


def test_decimal_inf() -> None:
    assert _decimal(float("inf")) is None


def test_decimal_neg_inf() -> None:
    assert _decimal(float("-inf")) is None


def test_decimal_none() -> None:
    assert _decimal(None) is None


def test_decimal_valid() -> None:
    assert _decimal(1.23456, places=2) == Decimal("1.23")


def test_analysis_period_days() -> None:
    assert AnalysisPeriod.WEEK.days() == 7
    assert AnalysisPeriod.YEAR.days() == 365
    assert AnalysisPeriod.MAX.days() == 99999
