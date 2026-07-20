from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from src.data.processor import (
    AnnouncementProcessor,
    FundProcessor,
    MarketIndexHistoryProcessor,
    MarketIndexProcessor,
    NavProcessor,
    NewsProcessor,
)


class TestFundProcessor:
    @pytest.fixture
    def processor(self) -> FundProcessor:
        return FundProcessor()

    def test_process_valid(self, processor: FundProcessor) -> None:
        pr = processor.process({"code": "110011", "name": "  Test Fund  ", "fund_type": "混合型"})
        assert pr.valid is True
        assert pr.data["name"] == "Test Fund"
        assert pr.data["fund_type"] == "mixed"
        assert pr.normalized.get("name") is True

    def test_process_invalid(self, processor: FundProcessor) -> None:
        pr = processor.process({"fund_type": "mixed"})
        assert pr.valid is False
        assert len(pr.issues) > 0

    def test_process_fee_normalization(self, processor: FundProcessor) -> None:
        pr = processor.process({"code": "110011", "name": "T", "fund_type": "mixed", "manage_fee": "1.5"})
        assert pr.valid is True
        assert pr.data["manage_fee"] == Decimal("0.015")


class TestNavProcessor:
    @pytest.fixture
    def processor(self) -> NavProcessor:
        return NavProcessor()

    def test_process_valid(self, processor: NavProcessor) -> None:
        pr = processor.process({"code": "110011", "nav_date": "2024-01-05", "unit_nav": "1.2345"})
        assert pr.valid is True
        assert pr.data["nav_date"] == date(2024, 1, 5)

    def test_process_future_date(self, processor: NavProcessor) -> None:
        pr = processor.process({"code": "110011", "nav_date": "2099-01-01", "unit_nav": "1.0"})
        assert pr.valid is False

    def test_process_missing_unit_nav(self, processor: NavProcessor) -> None:
        pr = processor.process({"code": "110011", "nav_date": "2024-01-05"})
        assert pr.valid is False


class TestMarketIndexProcessor:
    @pytest.fixture
    def processor(self) -> MarketIndexProcessor:
        return MarketIndexProcessor()

    def test_process_valid(self, processor: MarketIndexProcessor) -> None:
        pr = processor.process({"code": "000001", "name": "  上证指数  "})
        assert pr.valid is True
        assert pr.data["name"] == "上证指数"

    def test_process_missing_name(self, processor: MarketIndexProcessor) -> None:
        pr = processor.process({"code": "000001"})
        assert pr.valid is False


class TestMarketIndexHistoryProcessor:
    @pytest.fixture
    def processor(self) -> MarketIndexHistoryProcessor:
        return MarketIndexHistoryProcessor()

    def test_process_valid(self, processor: MarketIndexHistoryProcessor) -> None:
        pr = processor.process({"code": "000001", "trade_date": "2024-01-05", "close_price": "2965"})
        assert pr.valid is True


class TestNewsProcessor:
    @pytest.fixture
    def processor(self) -> NewsProcessor:
        return NewsProcessor()

    def test_process_valid(self, processor: NewsProcessor) -> None:
        pr = processor.process({"title": "  News  ", "url": "http://x.com", "source": "test"})
        assert pr.valid is True
        assert pr.data["title"] == "News"

    def test_process_missing_title(self, processor: NewsProcessor) -> None:
        pr = processor.process({"url": "http://x.com", "source": "test"})
        assert pr.valid is False


class TestAnnouncementProcessor:
    @pytest.fixture
    def processor(self) -> AnnouncementProcessor:
        return AnnouncementProcessor()

    def test_process_valid(self, processor: AnnouncementProcessor) -> None:
        pr = processor.process({"fund_code": "110011", "title": " 公告 ", "announcement_type": "分红"})
        assert pr.valid is True
        assert pr.data["title"] == "公告"

    def test_process_missing_fund_code(self, processor: AnnouncementProcessor) -> None:
        pr = processor.process({"title": "公告", "announcement_type": "分红"})
        assert pr.valid is False
