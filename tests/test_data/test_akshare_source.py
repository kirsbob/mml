from __future__ import annotations

from datetime import date
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock, patch

import pandas as pd
import pytest

from src.data.akshare_source import AKShareSource


@pytest.fixture
def source() -> AKShareSource:
    return AKShareSource()


def _make_ak_mock():
    ak = MagicMock()
    ak.fund_name_em.return_value = pd.DataFrame()
    ak.fund_info_em.return_value = pd.DataFrame()
    ak.fund_open_fund_info_em.return_value = pd.DataFrame()
    ak.stock_zh_index_spot_em.return_value = pd.DataFrame()
    ak.stock_zh_index_daily_em.return_value = pd.DataFrame()
    return ak


@pytest.mark.asyncio
async def test_fetch_fund_list_empty(source: AKShareSource) -> None:
    ak = _make_ak_mock()
    ak.fund_name_em.return_value = pd.DataFrame()
    with patch("src.data.akshare_source._get_ak", return_value=ak):
        result = await source.fetch_fund_list()
    assert result == []


@pytest.mark.asyncio
async def test_fetch_fund_list_success(source: AKShareSource) -> None:
    ak = _make_ak_mock()
    ak.fund_name_em.return_value = pd.DataFrame([
        {"基金代码": "110011", "基金简称": "易方达中小盘", "基金类型": "混合型", "基金管理人": "易方达基金", "成立日期": "2008-06-19", "基金规模": 100.5},
        {"基金代码": "110022", "基金简称": "易方达消费", "基金类型": "股票型", "基金管理人": "易方达基金", "成立日期": "2010-08-20", "基金规模": 200.3},
    ])
    with patch("src.data.akshare_source._get_ak", return_value=ak):
        result = await source.fetch_fund_list()
    assert len(result) == 2
    assert result[0]["code"] == "110011"
    assert result[0]["fund_type"] == "mixed"


@pytest.mark.asyncio
async def test_fetch_fund_detail_not_found(source: AKShareSource) -> None:
    ak = _make_ak_mock()
    with patch("src.data.akshare_source._get_ak", return_value=ak):
        result = await source.fetch_fund_detail("999999")
    assert result is None


@pytest.mark.asyncio
async def test_fetch_fund_detail_success(source: AKShareSource) -> None:
    ak = _make_ak_mock()
    ak.fund_info_em.return_value = pd.DataFrame([
        {"item": "基金简称", "value": "易方达中小盘混合"},
        {"item": "基金类型", "value": "混合型"},
        {"item": "基金管理人", "value": "易方达基金管理有限公司"},
        {"item": "基金经理", "value": "张坤"},
        {"item": "基金规模", "value": "150.25"},
        {"item": "管理费", "value": "1.50"},
        {"item": "托管费", "value": "0.25"},
        {"item": "风险等级", "value": "中高风险(R4)"},
    ])
    with patch("src.data.akshare_source._get_ak", return_value=ak):
        result = await source.fetch_fund_detail("110011")
    assert result is not None
    assert result["name"] == "易方达中小盘混合"


@pytest.mark.asyncio
async def test_fetch_fund_nav_success(source: AKShareSource) -> None:
    ak = _make_ak_mock()
    ak.fund_open_fund_info_em.return_value = pd.DataFrame([
        {"净值日期": "2024-01-05", "单位净值": 1.2345, "累计净值": 2.3456, "日增长率": 0.12},
    ])
    with patch("src.data.akshare_source._get_ak", return_value=ak):
        result = await source.fetch_fund_nav("110011")
    assert len(result) == 1
    assert result[0]["unit_nav"] == Decimal("1.2345")


@pytest.mark.asyncio
async def test_fetch_market_indices_success(source: AKShareSource) -> None:
    ak = _make_ak_mock()
    ak.stock_zh_index_spot_em.return_value = pd.DataFrame([
        {"指数代码": "000001", "指数名称": "上证指数", "交易所": "上海证券交易所", "指数类别": "综合指数"},
    ])
    with patch("src.data.akshare_source._get_ak", return_value=ak):
        result = await source.fetch_market_indices()
    assert len(result) == 1
    assert result[0]["code"] == "000001"


@pytest.mark.asyncio
async def test_fetch_index_history_success(source: AKShareSource) -> None:
    ak = _make_ak_mock()
    ak.stock_zh_index_daily_em.return_value = pd.DataFrame([
        {"日期": "2024-01-05", "开盘": 2950.0, "收盘": 2965.0, "最高": 2970.0, "最低": 2945.0, "成交量": 3.5e9, "成交额": 3.2e11, "涨跌幅": 0.52},
    ])
    with patch("src.data.akshare_source._get_ak", return_value=ak):
        result = await source.fetch_index_history("000001")
    assert len(result) == 1
    assert result[0]["close_price"] == Decimal("2965.0")


@pytest.mark.asyncio
async def test_health_check_success(source: AKShareSource) -> None:
    ak = _make_ak_mock()
    with patch("src.data.akshare_source._get_ak", return_value=ak):
        ok = await source.health_check()
    assert ok is True


@pytest.mark.asyncio
async def test_health_check_fail(source: AKShareSource) -> None:
    ak = _make_ak_mock()
    ak.fund_name_em.side_effect = Exception("API error")
    with patch("src.data.akshare_source._get_ak", return_value=ak):
        ok = await source.health_check()
    assert ok is False
