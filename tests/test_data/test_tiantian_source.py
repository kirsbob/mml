from __future__ import annotations

from unittest.mock import AsyncMock, patch

import httpx
import pytest

from src.data.tiantian import TianTianSource


@pytest.fixture
def source() -> TianTianSource:
    return TianTianSource()


@pytest.mark.asyncio
async def test_fetch_fund_list_success(source: TianTianSource) -> None:
    mock_resp = AsyncMock(spec=httpx.Response)
    mock_resp.status_code = 200
    mock_resp.text = '{"datas":["110011|易方达中小盘混合|混合型","110022|易方达消费行业|股票型"]}'
    with patch("httpx.AsyncClient.get", return_value=mock_resp):
        result = await source.fetch_fund_list()
    assert len(result) == 2
    assert result[0]["code"] == "110011"
    assert result[0]["name"] == "易方达中小盘混合"
    assert result[0]["fund_type"] == "mixed"


@pytest.mark.asyncio
async def test_fetch_fund_list_empty(source: TianTianSource) -> None:
    mock_resp = AsyncMock(spec=httpx.Response)
    mock_resp.status_code = 200
    mock_resp.text = '{"datas":[]}'
    with patch("httpx.AsyncClient.get", return_value=mock_resp):
        result = await source.fetch_fund_list()
    assert result == []


@pytest.mark.asyncio
async def test_fetch_fund_list_no_match(source: TianTianSource) -> None:
    mock_resp = AsyncMock(spec=httpx.Response)
    mock_resp.status_code = 200
    mock_resp.text = "no datas here"
    with patch("httpx.AsyncClient.get", return_value=mock_resp):
        result = await source.fetch_fund_list()
    assert result == []


@pytest.mark.asyncio
async def test_health_check_success(source: TianTianSource) -> None:
    mock_resp = AsyncMock(spec=httpx.Response)
    mock_resp.status_code = 200
    with patch("httpx.AsyncClient.get", return_value=mock_resp):
        ok = await source.health_check()
    assert ok is True


@pytest.mark.asyncio
async def test_health_check_fail(source: TianTianSource) -> None:
    with patch("httpx.AsyncClient.get", side_effect=Exception("Connection error")):
        ok = await source.health_check()
    assert ok is False
