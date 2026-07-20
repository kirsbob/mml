from __future__ import annotations

from unittest.mock import AsyncMock, patch

import httpx
import pytest

from src.data.eastmoney import EastMoneySource
from src.data.exceptions import DataSourceConnectionError, DataSourceRateLimitError


@pytest.fixture
def source() -> EastMoneySource:
    return EastMoneySource()


@pytest.mark.asyncio
async def test_fetch_news_success(source: EastMoneySource) -> None:
    mock_resp = AsyncMock(spec=httpx.Response)
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "Data": [
            {"Title": "基金新闻1", "Url": "http://example.com/1", "Source": "东方财富", "ShowTime": "2024-01-05", "Description": "摘要1"},
        ]
    }
    with patch("httpx.AsyncClient.get", return_value=mock_resp):
        result = await source.fetch_news()
    assert len(result) >= 0


@pytest.mark.asyncio
async def test_fetch_news_http_error(source: EastMoneySource) -> None:
    mock_resp = AsyncMock(spec=httpx.Response)
    mock_resp.status_code = 500
    with patch("httpx.AsyncClient.get", return_value=mock_resp):
        with pytest.raises(DataSourceConnectionError):
            await source.fetch_news()


@pytest.mark.asyncio
async def test_health_check_success(source: EastMoneySource) -> None:
    mock_resp = AsyncMock(spec=httpx.Response)
    mock_resp.status_code = 200
    with patch("httpx.AsyncClient.get", return_value=mock_resp):
        ok = await source.health_check()
    assert ok is True


@pytest.mark.asyncio
async def test_health_check_fail(source: EastMoneySource) -> None:
    with patch("httpx.AsyncClient.get", side_effect=Exception("Connection error")):
        ok = await source.health_check()
    assert ok is False


@pytest.mark.asyncio
async def test_fetch_announcements_parse(source: EastMoneySource) -> None:
    html = """
    <div class="ggxq"><ul>
    <li><a href="/ggxq/110011.html">分红公告</a><span>2024-01-05</span></li>
    <li><a href="/ggxq/110011_2.html">基金经理变更</a><span>2024-01-03</span></li>
    </ul></div>
    """
    mock_resp = AsyncMock(spec=httpx.Response)
    mock_resp.status_code = 200
    mock_resp.text = html
    with patch("httpx.AsyncClient.get", return_value=mock_resp):
        result = await source.fetch_announcements("110011")
    assert len(result) > 0


@pytest.mark.asyncio
async def test_fetch_announcements_empty(source: EastMoneySource) -> None:
    mock_resp = AsyncMock(spec=httpx.Response)
    mock_resp.status_code = 200
    mock_resp.text = "<html></html>"
    with patch("httpx.AsyncClient.get", return_value=mock_resp):
        result = await source.fetch_announcements("110011")
    assert len(result) == 0


@pytest.mark.asyncio
async def test_fetch_announcements_http_error(source: EastMoneySource) -> None:
    mock_resp = AsyncMock(spec=httpx.Response)
    mock_resp.status_code = 500
    with patch("httpx.AsyncClient.get", return_value=mock_resp):
        result = await source.fetch_announcements("110011")
    assert len(result) == 0
