from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from src.data.normalizer import (
    AnnouncementNormalizer,
    FundNormalizer,
    MarketIndexNormalizer,
    NavNormalizer,
    NewsNormalizer,
)


class TestFundNormalizer:
    @pytest.fixture
    def normalizer(self) -> FundNormalizer:
        return FundNormalizer()

    def test_normalize_name(self, normalizer: FundNormalizer) -> None:
        result = normalizer.normalize({"code": "110011", "name": "  易方达  中小盘  ", "fund_type": "混合型"})
        assert result["name"] == "易方达 中小盘"

    def test_normalize_fund_type(self, normalizer: FundNormalizer) -> None:
        assert normalizer.normalize({"code": "110011", "name": "Test", "fund_type": "混合型"})["fund_type"] == "mixed"
        assert normalizer.normalize({"code": "110011", "name": "Test", "fund_type": "股票型"})["fund_type"] == "stock"
        assert normalizer.normalize({"code": "110011", "name": "Test", "fund_type": "债券型"})["fund_type"] == "bond"
        assert normalizer.normalize({"code": "110011", "name": "Test", "fund_type": "货币型"})["fund_type"] == "money_market"
        assert normalizer.normalize({"code": "110011", "name": "Test", "fund_type": "指数型"})["fund_type"] == "index"
        assert normalizer.normalize({"code": "110011", "name": "Test", "fund_type": "QDII"})["fund_type"] == "qdii"
        assert normalizer.normalize({"code": "110011", "name": "Test", "fund_type": "unknown"})["fund_type"] == "offsite"

    def test_normalize_scale(self, normalizer: FundNormalizer) -> None:
        r = normalizer.normalize({"code": "110011", "name": "T", "fund_type": "mixed", "fund_scale": "150.5"})
        assert r["fund_scale"] == Decimal("150.5")

        r2 = normalizer.normalize({"code": "110011", "name": "T", "fund_type": "mixed", "fund_scale": -1})
        assert r2["fund_scale"] is None

    def test_normalize_fees(self, normalizer: FundNormalizer) -> None:
        r = normalizer.normalize({"code": "110011", "name": "T", "fund_type": "mixed", "manage_fee": "1.5"})
        assert r["manage_fee"] == Decimal("0.015")

        r2 = normalizer.normalize({"code": "110011", "name": "T", "fund_type": "mixed", "manage_fee": "0.015"})
        assert r2["manage_fee"] == Decimal("0.015")

    def test_normalize_risk_level(self, normalizer: FundNormalizer) -> None:
        r = normalizer.normalize({"code": "110011", "name": "T", "fund_type": "mixed", "risk_level": 3})
        assert r["risk_level"] == 3

        r2 = normalizer.normalize({"code": "110011", "name": "T", "fund_type": "mixed", "risk_level": 99})
        assert r2["risk_level"] == 5

        r3 = normalizer.normalize({"code": "110011", "name": "T", "fund_type": "mixed", "risk_level": 0})
        assert r3["risk_level"] == 1

    def test_normalize_company(self, normalizer: FundNormalizer) -> None:
        r = normalizer.normalize({"code": "110011", "name": "T", "fund_type": "mixed", "company": "易方达基金管理有限公司"})
        assert r["company"] == "易方达基金管理有限公司"

        r2 = normalizer.normalize({"code": "110011", "name": "T", "fund_type": "mixed", "company": "华夏基金（上海）"})
        assert r2["company"] == "华夏基金"

    def test_normalize_html_entities(self, normalizer: FundNormalizer) -> None:
        r = normalizer.normalize({"code": "110011", "name": "Test &amp; Fund", "fund_type": "混合型"})
        assert r["name"] == "Test & Fund"


class TestNavNormalizer:
    @pytest.fixture
    def normalizer(self) -> NavNormalizer:
        return NavNormalizer()

    def test_normalize_dates(self, normalizer: NavNormalizer) -> None:
        r = normalizer.normalize({"code": "110011", "nav_date": "2024-01-05", "unit_nav": "1.2345"})
        assert r["nav_date"] == date(2024, 1, 5)

        r2 = normalizer.normalize({"code": "110011", "nav_date": date(2024, 1, 5), "unit_nav": "1.2345"})
        assert r2["nav_date"] == date(2024, 1, 5)

    def test_normalize_future_date(self, normalizer: NavNormalizer) -> None:
        r = normalizer.normalize({"code": "110011", "nav_date": "2099-01-01", "unit_nav": "1.0"})
        assert r["nav_date"] is None

    def test_normalize_unit_nav(self, normalizer: NavNormalizer) -> None:
        r = normalizer.normalize({"code": "110011", "nav_date": "2024-01-05", "unit_nav": "1.2345"})
        assert r["unit_nav"] == Decimal("1.2345")

        r2 = normalizer.normalize({"code": "110011", "nav_date": "2024-01-05", "unit_nav": "0"})
        assert r2["unit_nav"] == Decimal("0")

        r3 = normalizer.normalize({"code": "110011", "nav_date": "2024-01-05", "unit_nav": "-1"})
        assert r3["unit_nav"] == Decimal("0")

    def test_normalize_daily_return(self, normalizer: NavNormalizer) -> None:
        r = normalizer.normalize({"code": "110011", "nav_date": "2024-01-05", "unit_nav": "1.0", "daily_return": "0.5"})
        assert r["daily_return"] == Decimal("0.5")

        r2 = normalizer.normalize({"code": "110011", "nav_date": "2024-01-05", "unit_nav": "1.0", "daily_return": "50"})
        assert r2["daily_return"] == Decimal("0.5")

    def test_normalize_old_date(self, normalizer: NavNormalizer) -> None:
        r = normalizer.normalize({"code": "110011", "nav_date": "1980-01-01", "unit_nav": "1.0"})
        assert r["nav_date"] is None


class TestMarketIndexNormalizer:
    @pytest.fixture
    def normalizer(self) -> MarketIndexNormalizer:
        return MarketIndexNormalizer()

    def test_normalize_history(self, normalizer: MarketIndexNormalizer) -> None:
        r = normalizer.normalize_history({
            "code": "000001", "trade_date": "2024-01-05",
            "open_price": "2950", "close_price": "2965",
            "volume": "3500000000", "change_pct": "0.52",
        })
        assert r["trade_date"] == date(2024, 1, 5)
        assert r["close_price"] == Decimal("2965")
        assert r["open_price"] == Decimal("2950")

    def test_normalize_negative_price(self, normalizer: MarketIndexNormalizer) -> None:
        r = normalizer.normalize_history({
            "code": "000001", "trade_date": "2024-01-05",
            "open_price": "-1",
        })
        assert r["open_price"] is None

    def test_normalize_change_pct(self, normalizer: MarketIndexNormalizer) -> None:
        r = normalizer.normalize_history({
            "code": "000001", "trade_date": "2024-01-05",
            "change_pct": "150",
        })
        assert r["change_pct"] == Decimal("1.5")


class TestNewsNormalizer:
    @pytest.fixture
    def normalizer(self) -> NewsNormalizer:
        return NewsNormalizer()

    def test_normalize_title(self, normalizer: NewsNormalizer) -> None:
        r = normalizer.normalize({"title": "  Test &amp; News  ", "url": "http://x.com", "source": "test"})
        assert r["title"] == "Test & News"


class TestAnnouncementNormalizer:
    @pytest.fixture
    def normalizer(self) -> AnnouncementNormalizer:
        return AnnouncementNormalizer()

    def test_normalize(self, normalizer: AnnouncementNormalizer) -> None:
        r = normalizer.normalize({"fund_code": "110011", "title": "  分红公告  ", "announcement_type": " 分红 "})
        assert r["title"] == "分红公告"
        assert r["announcement_type"] == "分红"
