from __future__ import annotations

import csv
import io
from decimal import Decimal
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from src.models.report import Report


def export_pdf(report: Any) -> bytes:
    """Render a report as PDF bytes using ReportLab."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4,
                            leftMargin=2 * cm, rightMargin=2 * cm,
                            topMargin=2 * cm, bottomMargin=2 * cm)

    styles = {
        "h1": ParagraphStyle("h1", fontSize=18, spaceAfter=12, textColor=colors.HexColor("#0d6efd")),
        "h2": ParagraphStyle("h2", fontSize=14, spaceAfter=8, spaceBefore=12,
                             textColor=colors.HexColor("#0d6efd")),
        "body": ParagraphStyle("body", fontSize=10, leading=14, spaceAfter=6),
        "small": ParagraphStyle("small", fontSize=8, textColor=colors.grey),
    }

    elements: list = []

    title = getattr(report, "title", None) or (report.get("title") if isinstance(report, dict) else "Report")
    elements.append(Paragraph(title, styles["h1"]))
    elements.append(Spacer(1, 0.3 * cm))

    for field, label, style_name in [
        ("summary", "摘要", "body"),
        ("market_review", "市场回顾", "body"),
        ("fund_analysis", "基金分析", "body"),
        ("portfolio_analysis", "组合分析", "body"),
        ("risk_analysis", "风险分析", "body"),
        ("suggestions", "下阶段建议", "body"),
    ]:
        text = None
        if isinstance(report, dict):
            text = report.get(field)
        elif hasattr(report, field):
            text = getattr(report, field)
        if text:
            elements.append(Paragraph(f"<b>{label}</b>", styles["h2"]))
            elements.append(Paragraph(_escape_pdf(text), styles[style_name]))
            elements.append(Spacer(1, 0.2 * cm))

    doc.build(elements)
    return buf.getvalue()


def _escape_pdf(text: str) -> str:
    """Replace unsafe chars for ReportLab Paragraph."""
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def export_positions_csv(positions: list[dict[str, Any]]) -> str:
    """Generate CSV string for positions export."""
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["基金代码", "基金名称", "份额", "成本", "现价", "市值", "收益", "收益率"])
    for p in positions:
        writer.writerow([
            p.get("fund_code", ""),
            p.get("fund_name", ""),
            _fmt(p.get("shares")),
            _fmt(p.get("avg_cost")),
            _fmt(p.get("current_price")),
            _fmt(p.get("current_value")),
            _fmt(p.get("total_return")),
            _fmt_pct(p.get("return_pct")),
        ])
    return output.getvalue()


def _fmt(v: Any) -> str:
    if v is None:
        return ""
    if isinstance(v, Decimal):
        return f"{float(v):.4f}" if abs(v) < 1000 else f"{float(v):.2f}"
    try:
        return f"{float(v):.4f}" if abs(float(v)) < 1000 else f"{float(v):.2f}"
    except (ValueError, TypeError):
        return str(v)


def _fmt_pct(v: Any) -> str:
    if v is None:
        return ""
    try:
        return f"{float(v):.2f}%"
    except (ValueError, TypeError):
        return str(v)
