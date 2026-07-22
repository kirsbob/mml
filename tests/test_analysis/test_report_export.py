from __future__ import annotations

from decimal import Decimal
from typing import Any

import pytest

from src.analysis.report_export import export_pdf, export_positions_csv


def test_export_positions_csv() -> None:
    positions = [
        {
            "fund_code": "000043",
            "fund_name": "嘉实美国成长",
            "shares": 100.0,
            "avg_cost": 12.5,
            "current_price": 13.0,
            "current_value": 1300.0,
            "total_return": 50.0,
            "return_pct": 4.0,
        },
        {
            "fund_code": "011036",
            "fund_name": "嘉实中证稀土",
            "shares": 200.0,
            "avg_cost": 9.0,
            "current_price": 8.5,
            "current_value": 1700.0,
            "total_return": -100.0,
            "return_pct": -5.56,
        },
    ]
    csv_str = export_positions_csv(positions)
    assert csv_str.startswith("基金代码,基金名称,份额,成本,现价,市值,收益,收益率")
    lines = csv_str.strip().split("\n")
    assert len(lines) == 3  # header + 2 rows
    assert "000043" in lines[1]
    assert "011036" in lines[2]
    # Check header count
    headers = lines[0].split(",")
    assert len(headers) == 8


def test_export_csv_empty() -> None:
    csv_str = export_positions_csv([])
    lines = csv_str.strip().split("\n")
    assert len(lines) == 1  # header only
    assert "基金代码" in lines[0]


def test_export_pdf_not_empty() -> None:
    """校验 PDF 输出非空，格式正确。"""
    class MockReport:
        id = 1
        title = "Test Report"
        summary = "This is a test summary"
        market_review = "Market is stable"
        fund_analysis = "Fund A performed well"
        portfolio_analysis = "Portfolio is balanced"
        risk_analysis = "No risks detected"
        suggestions = "Hold positions"
        content_markdown = "Full content"

    pdf_bytes = export_pdf(MockReport())
    assert len(pdf_bytes) > 100
    assert pdf_bytes[:4] == b"%PDF"


def test_export_pdf_from_dict() -> None:
    """测试从字典类型导出（report_service.get_report 返回 dict）。"""
    report_dict: dict[str, Any] = {
        "title": "Daily Report",
        "summary": "收益平稳",
        "fund_analysis": "基金A 收益率 2.1%",
    }
    pdf_bytes = export_pdf(report_dict)
    assert len(pdf_bytes) > 100
    assert pdf_bytes[:4] == b"%PDF"
