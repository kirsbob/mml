from __future__ import annotations

import html
from datetime import datetime
from typing import Any


def render_daily_email(
    portfolio_name: str,
    summary: dict[str, Any],
    positions: list[dict[str, Any]],
    suggestions: list[dict[str, Any]],
    optimization: dict[str, Any],
    alerts: list[dict[str, Any]],
    ai_summary: str = "",
    period_label: str = "每日复盘",
) -> tuple[str, str]:
    """Render an HTML email body. Returns (html, text)."""
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    total_value = summary.get("total_value", 0)
    total_return = summary.get("total_return", 0)
    return_pct = summary.get("return_pct", 0)
    position_count = summary.get("position_count", 0)
    cash_balance = summary.get("cash_balance", 0)

    pos_rows = "\n".join(
        f"<tr>"
        f"<td>{_n(p.get('fund_code','-'))}</td>"
        f"<td>{_n(p.get('fund_name','-'))}</td>"
        f"<td style='text-align:right'>{_fmt(p.get('current_value'))}</td>"
        f"<td style='text-align:right'>{_pct(p.get('return_pct'))}</td>"
        f"</tr>"
        for p in positions
    )

    sug_blocks = ""
    if not suggestions:
        sug_blocks = "<li>暂无触发建议，当前配置合理。</li>"
    else:
        for s in suggestions:
            pri = s.get("priority", "low")
            cls = (
                "danger" if pri == "high"
                else "warning" if pri == "medium"
                else "secondary"
            )
            sug_blocks += (
                f"<li class='text-{cls}'><strong>{_n(s.get('title'))}</strong> "
                f"<span class='badge bg-{cls}'>{pri}</span><br>"
                f"<span>{_n(s.get('description'))}</span><br>"
                f"<em class='small'>{_n(s.get('action'))}</em></li>"
            )

    alert_blocks = ""
    if not alerts:
        alert_blocks = "<li>没有未解决的风控告警。</li>"
    else:
        for a in alerts[:10]:
            sev = a.get("severity", "warning")
            cls = "danger" if sev == "critical" else "warning"
            alert_blocks += (
                f"<li class='text-{cls}'>[{sev.upper()}] {_n(a.get('title'))}</li>"
            )

    opt_html = ""
    if optimization:
        opt_html = (
            "<h4>市场状态与再平衡阈值</h4>"
            "<ul>"
            f"<li>市场状态：<strong>{_n(optimization.get('market_regime'))}</strong></li>"
            f"<li>当前阈值：{_pct_ratio(optimization.get('current_threshold'))} "
            f"→ 建议 {_pct_ratio(optimization.get('suggested_threshold'))}</li>"
            f"<li>置信度：{_pct(optimization.get('confidence'))}</li>"
            f"<li class='small'>{_n(optimization.get('reason'))}</li>"
            "</ul>"
        )

    ai_section = ""
    if ai_summary:
        ai_section = (
            "<h4>🤖 AI 综述</h4>"
            f"<div style='white-space:pre-wrap;border-left:3px solid #0d6efd;padding:6px 10px;background:#f8f9fa'>"
            f"{html.escape(ai_summary)}</div>"
        )

    body = f"""
<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="UTF-8"></head>
<body style="font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;color:#212529">
<h2 style="color:#0d6efd">FundPilot AI — {period_label}</h2>
<p style="color:#6c757d">{now} · 组合：{_n(portfolio_name)}</p>

<h4>账户概览</h4>
<table border="1" cellpadding="6" cellspacing="0" style="border-collapse:collapse">
<tr><td>总资产</td><td style="text-align:right"><strong>¥{_fmt(total_value)}</strong></td></tr>
<tr><td>现金</td><td style="text-align:right">¥{_fmt(cash_balance)}</td></tr>
<tr><td>累计收益</td><td style="text-align:right;color:{'green' if (total_return or 0)>=0 else 'red'}">{_fmt(total_return)}</td></tr>
<tr><td>收益率</td><td style="text-align:right;color:{'green' if (return_pct or 0)>=0 else 'red'}">{_pct(return_pct)}</td></tr>
<tr><td>持仓数</td><td style="text-align:right">{position_count}</td></tr>
</table>

{ai_section}

{opt_html}

<h4>持仓明细</h4>
<table border="1" cellpadding="6" cellspacing="0" style="border-collapse:collapse;width:100%">
<thead><tr><th>代码</th><th>名称</th><th style="text-align:right">市值</th><th style="text-align:right">收益率</th></tr></thead>
<tbody>{pos_rows}</tbody></table>

<h4>建议</h4>
<ul style="line-height:1.6">{sug_blocks}</ul>

<h4>风控告警</h4>
<ul style="line-height:1.6">{alert_blocks}</ul>

<hr><p class="small" style="color:#adb5bd">本邮件由 FundPilot AI 自动生成，不构成投资建议。</p>
</body></html>
"""

    text = (
        f"FundPilot AI — {period_label} ({now})\n"
        f"组合：{portfolio_name}\n"
        f"总资产：¥{_fmt(total_value)} 收益率：{_pct(return_pct)}\n\n"
        f"AI综述：\n{ai_summary or '（未启用）'}\n\n"
        f"建议：\n" + "\n".join(f"- {s.get('title')}: {s.get('action')}" for s in suggestions or [])
        or "暂无建议"
    )
    return body, text


def _n(v: Any) -> str:
    return html.escape(str(v)) if v is not None else "-"


def _fmt(v: Any) -> str:
    if v is None:
        return "-"
    try:
        return f"{float(v):,.2f}"
    except (TypeError, ValueError):
        return str(v)


def _pct(v: Any) -> str:
    if v is None:
        return "-"
    try:
        return f"{float(v):.2f}%"
    except (TypeError, ValueError):
        return str(v)


def _pct_ratio(v: Any) -> str:
    if v is None:
        return "-"
    try:
        return f"{float(v)*100:.1f}%"
    except (TypeError, ValueError):
        return str(v)