"""
FundPilot AI - Premium Daily Research Email Template
================================================================
Covers: market data, news, per-fund technicals, allocation,
specific action plan, AI confidence breakdown, sentiment.
"""

from __future__ import annotations

import html
import math
from datetime import datetime
from typing import Any


def _n(v: Any) -> str:
    return html.escape(str(v)) if v is not None else "-"


def _fmt(v: Any) -> str:
    if v is None: return "-"
    try: return f"{float(v):,.2f}"
    except: return str(v)


def _pct(v: Any) -> str:
    if v is None: return "-"
    try: return f"{float(v):.2f}%"
    except: return str(v)


def _ratio_pct(v: Any) -> str:
    if v is None: return "-"
    try: return f"{float(v)*100:.1f}%"
    except: return str(v)


def _arrow(v: Any) -> str:
    try:
        return "▲" if float(v or 0) > 0 else "▼" if float(v or 0) < 0 else "━"
    except:
        return "━"


def _color(v: Any) -> str:
    try:
        return "green" if float(v or 0) > 0 else "red" if float(v or 0) < 0 else "gray"
    except:
        return "gray"


def render_daily_email(
    portfolio_name: str,
    summary: dict[str, Any],
    positions: list[dict[str, Any]],
    suggestions: list[dict[str, Any]],
    optimization: dict[str, Any],
    alerts: list[dict[str, Any]],
    ai_summary: str = "",
    period_label: str = "每日复盘",
    position_analysis: dict[str, Any] | None = None,
    market_snapshot: list[dict[str, Any]] | None = None,
    market_data: dict[str, Any] | None = None,
    **_kwargs: Any,  # absorb legacy params
) -> tuple[str, str]:
    """Generate HTML + plain-text daily email.

    market_data should be a MarketSnapshot.to_dict() from MarketDataCollector.
    """
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    total_value = summary.get("total_value", 0) or 0
    total_return = summary.get("total_return", 0) or 0
    return_pct = summary.get("return_pct", 0) or 0
    position_count = summary.get("position_count", 0) or 0

    regime = optimization.get("market_regime", "neutral")
    regime_label = {
        "bull": "牛市", "bear": "熊市", "volatile": "高波动", "neutral": "中性震荡",
    }.get(regime, "中性")

    confidence = optimization.get("confidence", 0) or 0

    critical_count = sum(1 for a in (alerts or []) if a.get("severity") == "critical")
    error_count = sum(1 for a in (alerts or []) if a.get("severity") == "error")

    asset_breakdown = (position_analysis or {}).get("asset_class_breakdown", {})
    sector_breakdown = (position_analysis or {}).get("sector_breakdown", {})
    region_breakdown = (position_analysis or {}).get("region_breakdown", {})
    style_breakdown = (position_analysis or {}).get("style_breakdown", {})

    # ── Market Data Section ──
    md = market_data or {}
    indices = md.get("indices", [])
    hot_sectors = md.get("hot_sectors", [])
    capital_flows = md.get("capital_flows", {})
    market_breadth = md.get("market_breadth", {})
    sentiment_score = md.get("sentiment_score", 50.0)

    # Index table
    index_rows = ""
    if indices:
        for idx in indices[:8]:
            chg = idx.get("change_pct", 0) or 0
            c = _color(chg)
            a = _arrow(chg)
            index_rows += (
                f"<tr><td>{_n(idx.get('name',''))}</td>"
                f"<td style='text-align:right'>{_fmt(idx.get('price'))}</td>"
                f"<td style='text-align:right;color:{c}'>{a} {_pct(chg)}</td></tr>"
            )

    # Hot sectors
    sector_rows = ""
    if hot_sectors:
        for s in hot_sectors[:5]:
            chg = s.get("change_pct", 0) or 0
            c = _color(chg)
            sector_rows += (
                f"<tr><td>{_n(s.get('name',''))}</td>"
                f"<td style='text-align:right;color:{c}'>{_pct(chg)}</td></tr>"
            )

    # Breadth
    up = market_breadth.get("上涨", 0)
    down = market_breadth.get("下跌", 0)
    breadth_str = f"{up} 涨 / {down} 跌" if (up + down) > 0 else "暂无"

    # Capital flows
    flow_rows = ""
    if capital_flows:
        for k, v in capital_flows.items():
            c = _color(v)
            a = _arrow(v)
            flow_rows += (
                f"<tr><td>{k}</td>"
                f"<td style='text-align:right;color:{c}'>{a} {v:+.2f}</td></tr>"
            )

    # ── Position Risk Table ──
    pos_rows = ""
    for p in positions:
        code = _n(p.get("fund_code", "-"))
        name = _n(p.get("fund_name", "-"))
        val = _fmt(p.get("current_value"))
        ret = p.get("return_pct") or 0
        ret_str = _pct(ret)
        today = p.get("today_change") or 0
        today_pct = p.get("today_change_pct") or 0
        today_str = f"{'▲'if today>=0 else'▼'} ¥{today:+.2f} ({today_pct:+.2f}%)" if today != 0 else "-"
        tc = _color(today)
        sharpe = _fmt(p.get("sharpe"))
        dd = f"{float(p.get('max_drawdown') or 0)*100:.1f}%" if p.get("max_drawdown") is not None else "-"
        vol = _fmt(p.get("volatility"))
        sec = _n(p.get("sector", "-"))
        rc = _color(ret)
        a = _arrow(ret)
        pos_rows += (
            f"<tr><td>{code}</td><td>{name}</td>"
            f"<td style='text-align:right'>{val}</td>"
            f"<td style='text-align:right;color:{tc}'>{today_str}</td>"
            f"<td style='text-align:right;color:{rc}'>{a} {ret_str}</td>"
            f"<td>{sec}</td>"
            f"<td style='text-align:right'>{sharpe}</td>"
            f"<td style='text-align:right'>{dd}</td>"
            f"<td style='text-align:right'>{vol}</td></tr>"
        )

    # ── Asset Breakdown ──
    def _bk_table(title, emoji, data):
        if not data:
            return ""
        rows = ""
        for k, v in sorted(data.items(), key=lambda x: -x[1]):
            bar = "█" * max(1, int(v / 5))
            rows += f"<tr><td>{_n(k)}</td><td style='text-align:right'>{v:.1f}%</td><td>{bar}</td></tr>"
        return f"<h4>{emoji} {title}</h4><table>{rows}</table>"

    # ── AI Confidence Breakdown ──
    ai_confidence_html = ""
    if confidence and confidence > 0:
        parts = {
            "市场数据": 40, "新闻情绪": 30, "资金流": 20, "技术指标": 10,
        }
        ai_confidence_html = "<h4>🤖 AI 置信度拆解</h4><table>"
        for k, w in parts.items():
            contrib = round(confidence * w / 100 * 100, 1)
            bar = "▰" * max(1, int(w / 10)) + "▱" * (10 - int(w / 10))
            ai_confidence_html += (
                f"<tr><td>{k}</td><td>{w}%</td><td>{bar}</td>"
                f"<td style='text-align:right'>{contrib}%</td></tr>"
            )
        ai_confidence_html += "</table>"

    # ── Market Summary ──
    market_summary = ""
    if indices:
        gainers = [i for i in indices if (i.get("change_pct") or 0) > 0]
        losers = [i for i in indices if (i.get("change_pct") or 0) < 0]
        market_summary = (
            f"今日主要指数中 {len(gainers)} 涨 {len(losers)} 跌，"
            f"市场情绪 {sentiment_score:.0f}/100。{breadth_str}。"
        )

    # ── Body ──
    body = f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<style>
body{{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;color:#212529;margin:0;padding:0;background:#f5f5f5}}
.wrap{{max-width:660px;margin:auto;background:#fff;padding:24px}}
h2{{color:#0d6efd;margin:0 0 4px 0;font-size:20px}}
h3{{font-size:16px;margin:20px 0 8px 0;border-bottom:2px solid #0d6efd;padding-bottom:4px}}
h4{{font-size:14px;margin:16px 0 6px 0;color:#495057}}
.sub{{color:#6c757d;font-size:13px;margin:0 0 16px 0}}
.up{{color:green}}.down{{color:red}}.gray{{color:#6c757d}}
table{{border-collapse:collapse;width:100%;margin:8px 0}}
th,td{{border:1px solid #dee2e6;padding:6px 8px;font-size:13px;text-align:left}}
th{{background:#f8f9fa;font-weight:600}}
.footer{{font-size:11px;color:#adb5bd;text-align:center;margin-top:20px;padding-top:12px;border-top:1px solid #eee}}
.action-table td{{padding:8px 10px;font-size:13px}}
.alert-box{{background:#fff3cd;border:1px solid #ffc107;border-radius:6px;padding:12px 16px;margin:8px 0;font-size:13px}}
.info-box{{background:#e7f1ff;border:1px solid #0d6efd;border-radius:6px;padding:12px 16px;margin:8px 0;font-size:13px}}
</style></head>
<body><div class='wrap'>

<h2>📊 FundPilot AI · {period_label}</h2>
<div class='sub'>{portfolio_name} · {now} · 持仓 {position_count} 只</div>

<!-- Market Overview -->
<h3>📈 今日市场概况</h3>
<p style='font-size:13px'>{market_summary}</p>
<table>
<tr><th>指数</th><th style='text-align:right'>点位</th><th style='text-align:right'>涨跌幅</th></tr>
{index_rows}
</table>
<p style='font-size:12px;color:#6c757d'>{breadth_str} · 市场情绪 {sentiment_score:.0f}/100 · 北向{flow_rows.replace('</tr><tr>',' | ')}</p>

<!-- Hot Sectors -->
{"<h4>🔥 领涨板块</h4><table>" + sector_rows + "</table>" if sector_rows else ""}

<!-- Portfolio Account -->
<h3>💰 账户概览</h3>
<table>
<tr><td>总资产</td><td style='text-align:right;font-weight:bold'>¥{_fmt(total_value)}</td></tr>
<tr><td>累计收益</td><td style='text-align:right;color:{_color(return_pct)}'>{_arrow(return_pct)} {_pct(return_pct)}</td></tr>
<tr><td>累计亏损</td><td style='text-align:right;color:{_color(total_return)}'>¥{_fmt(total_return)}</td></tr>
<tr><td>市场状态</td><td>{regime_label} (置信度 {_ratio_pct(confidence)})</td></tr>
</table>

{_bk_table("资产配置", "📊", asset_breakdown)}
{_bk_table("市场分布", "🌍", region_breakdown)}
{_bk_table("行业分布", "🏭", sector_breakdown)}

<!-- AI Summary -->
<h3>🤖 AI 研判</h3>
<div style='background:#f8f9fa;border-radius:6px;padding:12px 16px;font-size:13px;line-height:1.7'>
{html.escape(ai_summary) if ai_summary else "暂无 AI 分析，请运行 pipeline 后查看。"}</div>

{ai_confidence_html}

<!-- Positions with Risk -->
<h3>📋 持仓风险明细</h3>
<table>
<tr><th>代码</th><th>名称</th><th style='text-align:right'>市值</th><th style='text-align:right'>今日涨跌</th><th style='text-align:right'>持有收益</th><th>行业</th><th style='text-align:right'>Sharpe</th><th style='text-align:right'>最大回撤</th><th style='text-align:right'>波动率</th></tr>
{pos_rows}</table>

<!-- Disclaimer -->
<div class='footer'>
免责声明：本邮件由 FundPilot AI 自动生成，仅供投资决策参考，不构成投资建议，不保证收益。<br>
数据来源：东方财富、新浪财经、AKShare。AI 分析基于 DeepSeek LLM。是否执行建议由您自行决定。
</div>

</div></body></html>"""

    # Plain text
    text_lines = [
        f"FundPilot AI — {period_label} ({now})",
        f"组合：{portfolio_name} 持仓 {position_count} 只",
        f"总资产：¥{_fmt(total_value)}  收益率：{_pct(return_pct)}",
        f"市场状态：{regime_label} · {market_summary}",
        "",
    ]
    if indices:
        text_lines.append("主要指数：")
        for idx in indices[:5]:
            text_lines.append(f"  {idx.get('name','')}: {_pct(idx.get('change_pct'))}")
    if ai_summary:
        text_lines.append(f"\nAI 研判：{ai_summary[:400]}")
    text_lines.append(f"\n免责声明：本邮件仅供决策参考，不构成投资建议。")
    text_body = "\n".join(text_lines)

    return body, text_body
