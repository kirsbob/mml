from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from src.data.validator import (
    AnnouncementValidator,
    FundValidator,
    MarketIndexHistoryValidator,
    MarketIndexValidator,
    NavValidator,
    NewsValidator,
    ValidationResult,
)


class TestFundValidator:
    @pytest.fixture
    def validator(self) -> FundValidator:
        return FundValidator()

    def test_valid_fund(self, validator: FundValidator) -> None:
        r = validator.validate({"code": "110011", "name": "Test", "fund_type": "mixed"})
        assert r.passed is True

    def test_missing_code(self, validator: FundValidator) -> None:
        r = validator.validate({"name": "Test", "fund_type": "mixed"})
        assert r.passed is False
        assert any("code" in i.field for i in r.issues)

    def test_missing_name(self, validator: FundValidator) -> None:
        r = validator.validate({"code": "110011", "fund_type": "mixed"})
        assert r.passed is False

    def test_unknown_type(self, validator: FundValidator) -> None:
        r = validator.validate({"code": "110011", "name": "Test", "fund_type": "alien"})
        assert r.passed is True
        assert any("fund_type" in i.field for i in r.issues)

    def test_risk_level_range(self, validator: FundValidator) -> None:
        r = validator.validate({"code": "110011", "name": "T", "fund_type": "mixed", "risk_level": 6})
        assert r.passed is True
        assert any("risk_level" in i.field for i in r.issues)

    def test_high_fee_warning(self, validator: FundValidator) -> None:
        r = validator.validate({"code": "110011", "name": "T", "fund_type": "mixed", "manage_fee": "0.15"})
        assert any("manage_fee" in i.field for i in r.issues)


class TestNavValidator:
    @pytest.fixture
    def validator(self) -> NavValidator:
        return NavValidator()

    def test_valid_nav(self, validator: NavValidator) -> None:
        r = validator.validate({"code": "110011", "nav_date": date(2024, 1, 5), "unit_nav": Decimal("1.2345")})
        assert r.passed is True

    def test_missing_date(self, validator: NavValidator) -> None:
        r = validator.validate({"code": "110011", "unit_nav": Decimal("1.0")})
        assert r.passed is False
        assert any("nav_date" in i.field for i in r.issues)

    def test_missing_unit_nav(self, validator: NavValidator) -> None:
        r = validator.validate({"code": "110011", "nav_date": date(2024, 1, 5)})
        assert r.passed is False

    def test_future_date(self, validator: NavValidator) -> None:
        r = validator.validate({"code": "110011", "nav_date": date(2099, 1, 1), "unit_nav": Decimal("1.0")})
        assert r.passed is False

    def test_accum_less_than_unit(self, validator: NavValidator) -> None:
        r = validator.validate({"code": "110011", "nav_date": date(2024, 1, 5), "unit_nav": Decimal("2.0"), "accum_nav": Decimal("1.5")})
        assert r.passed is True
        assert any("accum_nav" in i.field for i in r.issues)

    def test_extreme_daily_return(self, validator: NavValidator) -> None:
        r = validator.validate({"code": "110011", "nav_date": date(2024, 1, 5), "unit_nav": Decimal("1.0"), "daily_return": Decimal("99")})
        assert r.passed is True
        assert any("daily_return" in i.field for i in r.issues)


class TestMarketIndexValidator:
    @pytest.fixture
    def validator(self) -> MarketIndexValidator:
        return MarketIndexValidator()

    def test_valid(self, validator: MarketIndexValidator) -> None:
        r = validator.validate({"code": "000001", "name": "上证指数"})
        assert r.passed is True

    def test_missing_code(self, validator: MarketIndexValidator) -> None:
        r = validator.validate({"name": "上证指数"})
        assert r.passed is False


class TestMarketIndexHistoryValidator:
    @pytest.fixture
    def validator(self) -> MarketIndexHistoryValidator:
        return MarketIndexHistoryValidator()

    def test_valid(self, validator: MarketIndexHistoryValidator) -> None:
        r = validator.validate({"code": "000001", "trade_date": date(2024, 1, 5), "close_price": Decimal("2965")})
        assert r.passed is True

    def test_future_date(self, validator: MarketIndexHistoryValidator) -> None:
        r = validator.validate({"code": "000001", "trade_date": date(2099, 1, 1), "close_price": Decimal("2965")})
        assert r.passed is False


class TestNewsValidator:
    @pytest.fixture
    def validator(self) -> NewsValidator:
        return NewsValidator()

    def test_valid(self, validator: NewsValidator) -> None:
        r = validator.validate({"title": "News", "url": "http://x.com", "source": "test"})
        assert r.passed is True

    def test_missing_title(self, validator: NewsValidator) -> None:
        r = validator.validate({"url": "http://x.com", "source": "test"})
        assert r.passed is False


class TestAnnouncementValidator:
    @pytest.fixture
    def validator(self) -> AnnouncementValidator:
        return AnnouncementValidator()

    def test_valid(self, validator: AnnouncementValidator) -> None:
        r = validator.validate({"fund_code": "110011", "title": "公告", "announcement_type": "分红"})
        assert r.passed is True

    def test_missing_fund_code(self, validator: AnnouncementValidator) -> None:
        r = validator.validate({"title": "公告", "announcement_type": "分红"})
        assert r.passed is False
