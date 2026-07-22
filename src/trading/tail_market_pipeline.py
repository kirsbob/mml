"""
FundPilot AI -- 14:50 尾盘估值流水线 (Tail Market Pipeline)
=============================================================
配置驱动、多源降级的实时资产估值引擎。
所有接口均为真实 HTTP 调用，严禁 Mock 数据。
支持 A 股主题 / ETF / 港股 / QDII / 商品 / 量化 / 债基 共 7 大类资产。
"""

from __future__ import annotations

import json
import logging
import re
import time
from dataclasses import dataclass, field
from typing import Any

import requests

from src.trading.portfolio_config import (
    A_SHARE_ETF,
    A_SHARE_THEME,
    BOND_FIXED,
    COMMODITY,
    HK_SHARE,
    QDII_GLOBAL,
    QDII_US,
    QUANT,
    MY_PORTFOLIO,
    STRATEGY_CONFIG,
    ASSET_TYPE_LABELS,
)

logger = logging.getLogger(__name__)

HTTP_TIMEOUT = 3.0
HTTP_HEADERS: dict[str, str] = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/128.0.0.0 Safari/537.36"
    ),
    "Referer": "https://fund.eastmoney.com/",
}
_SESSION: requests.Session | None = None


def _session() -> requests.Session:
    global _SESSION
    if _SESSION is None:
        _SESSION = requests.Session()
        _SESSION.headers.update(HTTP_HEADERS)
    return _SESSION


@dataclass
class ValuationRow:
    fund_code: str
    fund_name: str
    asset_type: int
    asset_label: str
    hold_amount: float
    cost_amount: float
    estimated_nav: float | None = None
    estimated_change_pct: float = 0.0
    estimated_pnl: float = 0.0
    hold_return_pct: float = 0.0
    hold_return_val: float = 0.0
    data_source: str = ""
    action: str = "按兵不动"
    action_reason: str = ""
    errors: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "fund_code": self.fund_code,
            "fund_name": self.fund_name,
            "asset_type": self.asset_label,
            "hold_amount": self.hold_amount,
            "estimated_change_pct": round(self.estimated_change_pct, 4),
            "estimated_pnl": round(self.estimated_pnl, 2),
            "hold_return_pct": round(self.hold_return_pct, 2),
            "hold_return_val": round(self.hold_return_val, 2),
            "action": self.action,
            "action_reason": self.action_reason,
            "data_source": self.data_source,
        }


# ── API 数据采集函数 ───────────────────────────────────────


def _fetch_eastmoney_estimate(code: str) -> dict[str, Any] | None:
    """东方财富盘中估值 JSONP 接口。"""
    url = f"https://fundgz.1234567.com.cn/js/{code}.js"
    try:
        resp = _session().get(url, timeout=HTTP_TIMEOUT)
        resp.raise_for_status()
        m = re.search(r"jsonpgz\((.+)\)", resp.text)
        if m:
            data = json.loads(m.group(1))
            return {
                "estimated_nav": float(data["gsz"]),
                "estimated_change_pct": float(data["gszzl"]),
                "latest_nav": float(data["dwjz"]),
                "nav_date": data.get("jzrq", ""),
            }
    except Exception as e:
        logger.debug("eastmoney estimate failed for %s: %s", code, e)
    return None


def _fetch_sina_future(symbol: str) -> dict[str, Any] | None:
    """新浪期货实时行情 (用于 QDII 和商品)。"""
    url = f"https://hq.sinajs.cn/list={symbol}"
    headers = {**HTTP_HEADERS, "Referer": "https://finance.sina.com.cn/"}
    try:
        resp = requests.get(url, headers=headers, timeout=HTTP_TIMEOUT)
        resp.encoding = "gbk"
        resp.raise_for_status()
        line = resp.text.strip()
        m = re.search(r'"(.+)"', line)
        if not m:
            return None
        content = m.group(1).strip()
        if not content:
            return None
        parts = content.split(",")
        if len(parts) >= 8:
            cur = float(parts[3]) if parts[3] else 0.0
            prev_close = float(parts[4]) if parts[4] else 0.0
            pct = (
                (cur - prev_close) / prev_close * 100
                if prev_close > 0 and cur > 0
                else 0.0
            )
            return {"name": parts[0], "price": cur, "change_pct": pct}
    except Exception as e:
        logger.debug("sina future %s failed: %s", symbol, e)
    return None


def _fetch_sina_index(code: str) -> dict[str, Any] | None:
    """新浪指数/ETF实时行情。

    Sina format: name, open, yesterday_close, current, high, low, ...
    Compute change% = (current - yesterday_close) / yesterday_close * 100"""
    url = f"https://hq.sinajs.cn/list={code}"
    headers = {**HTTP_HEADERS, "Referer": "https://finance.sina.com.cn/"}
    try:
        resp = requests.get(url, headers=headers, timeout=HTTP_TIMEOUT)
        resp.encoding = "gbk"
        resp.raise_for_status()
        line = resp.text.strip()
        m = re.search(r'"(.+)"', line)
        if not m:
            return None
        content = m.group(1).strip()
        if not content:
            return None
        parts = content.split(",")
        if len(parts) >= 4:
            yesterday = float(parts[2]) if parts[2] else 0.0
            current = float(parts[3]) if parts[3] else 0.0
            pct = (
                (current - yesterday) / yesterday * 100
                if yesterday > 0
                else 0.0
            )
            return {"change_pct": pct}
    except Exception as e:
        logger.debug("sina index %s failed: %s", code, e)
    return None


def _fetch_eastmoney_nav(code: str) -> dict[str, Any] | None:
    """东方财富官方净值历史 (T+1 确认净值)。"""
    url = f"https://fund.eastmoney.com/pingzhongdata/{code}.js"
    try:
        resp = _session().get(url, timeout=HTTP_TIMEOUT)
        resp.raise_for_status()
        m = re.search(r"var Data_netWorthTrend = (\[.+?\])", resp.text, re.DOTALL)
        if m:
            trend = json.loads(m.group(1))
            if trend:
                latest = trend[-1]
                from datetime import datetime

                return {
                    "nav": float(latest["y"]),
                    "date": datetime.fromtimestamp(latest["x"] / 1000).strftime(
                        "%Y-%m-%d"
                    ),
                }
    except Exception as e:
        logger.debug("eastmoney nav failed for %s: %s", code, e)
    return None


# ── 主估值引擎 ──────────────────────────────────────────────


class TailMarketEstimator:
    """14:50 尾盘估值器。"""

    def __init__(self, portfolio: list[dict] | None = None) -> None:
        self._portfolio = portfolio or MY_PORTFOLIO

    def estimate_all(self) -> list[ValuationRow]:
        rows: list[ValuationRow] = []
        for item in self._portfolio:
            code = str(item["code"])
            atype = item["asset_type"]
            label = ASSET_TYPE_LABELS.get(atype, "未知")
            row = ValuationRow(
                fund_code=code,
                fund_name=item["name"],
                asset_type=atype,
                asset_label=label,
                hold_amount=float(item["hold_amount"]),
                cost_amount=float(item["cost_amount"]),
            )
            row.hold_return_val = row.hold_amount - row.cost_amount
            if row.cost_amount > 0:
                row.hold_return_pct = (
                    (row.hold_amount - row.cost_amount) / row.cost_amount * 100
                )

            try:
                self._dispatch(row, item)
            except Exception as e:
                row.errors.append(str(e))
                row.action = "数据异常"

            self._assign_action(row, item)
            rows.append(row)
        return rows

    def _dispatch(self, row: ValuationRow, item: dict) -> None:
        atype = item["asset_type"]
        code = row.fund_code

        # 所有类型: 优先走东财盘中估值
        est = _fetch_eastmoney_estimate(code)
        if est and est["estimated_change_pct"] != 0.0:
            row.estimated_change_pct = est["estimated_change_pct"]
            row.estimated_nav = est["estimated_nav"]
            row.estimated_pnl = (
                row.hold_amount
                * row.estimated_change_pct
                / 100
                / (1 + row.estimated_change_pct / 100)
            )
            row.data_source = "东方财富盘中估值"
            return

        # 估值接口不可用时的降级链
        if atype in (QDII_US, QDII_GLOBAL):
            self._fallback_qdii(row, item)
        elif atype == COMMODITY:
            self._fallback_commodity(row, item)
        elif atype == QUANT:
            self._fallback_quant(row, item)
        elif atype in (A_SHARE_THEME, A_SHARE_ETF, HK_SHARE):
            self._fallback_etf_index(row, item)
        else:
            row.estimated_pnl = 0.0
            row.data_source = "无盘中估值"

    def _fallback_qdii(self, row: ValuationRow, item: dict) -> None:
        """美股 QDII：新浪美股期指日内波幅。"""
        future_sym = item.get("future_symbol", "sys_nq")
        fd = _fetch_sina_future(future_sym)
        if not fd:
            # Try alternate CME symbols
            for alt in ["hf_NQ", "hf_ES"]:
                fd = _fetch_sina_future(alt)
                if fd:
                    break
        if fd and fd["change_pct"] is not None and fd["change_pct"] != 0:
            row.estimated_change_pct = fd["change_pct"] * 0.85
            row.estimated_pnl = row.hold_amount * row.estimated_change_pct / 100
            row.data_source = f"美股期指({future_sym})"
        else:
            row.estimated_pnl = 0.0
            row.data_source = "期指未开盘(安全计入0)"

    def _fallback_commodity(self, row: ValuationRow, item: dict) -> None:
        """商品基金：关联 ETF 行情。"""
        etf_code = item.get("etf_code")
        if etf_code:
            idx = _fetch_sina_index(etf_code)
            if idx and idx["change_pct"] != 0:
                row.estimated_change_pct = idx["change_pct"]
                row.estimated_pnl = (
                    row.hold_amount * row.estimated_change_pct / 100
                )
                row.data_source = f"新浪ETF行情({etf_code})"
                return
        row.estimated_pnl = 0.0
        row.data_source = "商品行情获取失败"

    def _fallback_quant(self, row: ValuationRow, item: dict) -> None:
        """量化基金：中证1000 Beta 估算。"""
        index_code = item.get("index_code", "sz399101")
        idx = _fetch_sina_index(index_code)
        if idx:
            beta = 1.0
            row.estimated_change_pct = idx["change_pct"] * beta
            row.estimated_pnl = (
                row.hold_amount * row.estimated_change_pct / 100
            )
            row.data_source = f"Beta估算({index_code})"
            return
        row.estimated_pnl = 0.0
        row.data_source = "指数行情获取失败"

    def _fallback_etf_index(self, row: ValuationRow, item: dict) -> None:
        """A股/港股：关联 ETF 实时行情。"""
        etf_code = item.get("etf_code")
        if etf_code:
            idx = _fetch_sina_index(etf_code)
            if idx and idx["change_pct"] != 0:
                row.estimated_change_pct = idx["change_pct"]
                row.estimated_pnl = (
                    row.hold_amount * row.estimated_change_pct / 100
                )
                row.data_source = f"新浪ETF行情({etf_code})"
                return
        row.estimated_pnl = 0.0
        row.data_source = "ETF行情获取失败"

    def summary(self, rows: list[ValuationRow]) -> dict[str, Any]:
        total_pnl = sum(r.estimated_pnl for r in rows)
        total_hold = sum(r.hold_amount for r in rows)
        by_type: dict[str, float] = {}
        for r in rows:
            by_type[r.asset_label] = by_type.get(r.asset_label, 0) + r.hold_amount
        alerts = [r for r in rows if r.action != "按兵不动"]
        return {
            "total_value": total_hold,
            "total_estimated_pnl": round(total_pnl, 2),
            "total_estimated_change_pct": round(
                total_pnl / (total_hold - total_pnl) * 100, 2
            )
            if total_hold > 0 and total_hold != total_pnl
            else 0.0,
            "position_count": len(rows),
            "alert_count": len(alerts),
            "alerts": [a.to_dict() for a in alerts],
            "by_asset_type": {k: round(v, 2) for k, v in by_type.items()},
            "details": [r.to_dict() for r in rows],
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        }

    def _assign_action(self, row: ValuationRow, item: dict) -> None:
        cfg = STRATEGY_CONFIG
        chg = row.estimated_change_pct
        hold = row.hold_return_pct
        up = item.get("threshold_up", cfg["take_profit"])
        down = item.get("threshold_down", cfg["stop_loss"])
        if hold <= down:
            row.action, row.action_reason = (
                "严格止损", f"持有亏损 {hold:.1f}% 达止损线 {down}%"
            )
        elif hold >= up:
            row.action, row.action_reason = (
                "减仓止盈", f"持有盈利 {hold:.1f}% 达止盈线 {up}%"
            )
        elif chg >= cfg["alert_threshold_up"]:
            row.action, row.action_reason = (
                "高抛关注", f"单日涨幅 {chg:.2f}% 超预警"
            )
        elif chg <= cfg["alert_threshold_down"]:
            row.action, row.action_reason = (
                "分批加仓", f"单日跌幅 {chg:.2f}% 超预警"
            )
        elif hold <= -8:
            row.action, row.action_reason = (
                "补仓观察", f"持有亏损 {hold:.1f}%"
            )


def run_tail_market_valuation() -> dict[str, Any]:
    estimator = TailMarketEstimator()
    return estimator.summary(estimator.estimate_all())


if __name__ == "__main__":
    print(json.dumps(run_tail_market_valuation(), ensure_ascii=False, indent=2))
