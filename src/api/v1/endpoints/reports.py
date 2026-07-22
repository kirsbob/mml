from fastapi import APIRouter, Depends, Query, Response
from fastapi.responses import HTMLResponse, PlainTextResponse, StreamingResponse

from src.api.v1.dependencies import get_report_generator, get_report_service
from src.analysis.report_generator import ReportGenerator
from src.analysis.report_export import export_pdf, export_positions_csv
from src.services.report_service import ReportService

router = APIRouter(prefix="/reports", tags=["Reports"])


@router.get("")
async def list_reports(
    user_id: int = Query(1),
    report_service: ReportService = Depends(get_report_service),
):
    return {"data": await report_service.list_user_reports(user_id)}


@router.get("/{report_id}")
async def get_report(
    report_id: int,
    report_service: ReportService = Depends(get_report_service),
):
    return {"data": await report_service.get_report(report_id)}


@router.post("/generate")
async def generate_report(
    report_type: str = Query("daily", description="daily/weekly/monthly"),
    user_id: int = Query(1),
    portfolio_id: int = Query(1),
    generator: ReportGenerator = Depends(get_report_generator),
):
    if report_type == "daily":
        report = await generator.generate_daily_report(user_id, portfolio_id)
    elif report_type == "weekly":
        report = await generator.generate_weekly_report(user_id, portfolio_id)
    elif report_type == "monthly":
        report = await generator.generate_monthly_report(user_id, portfolio_id)
    else:
        return {"data": None, "error": f"Unknown report type: {report_type}"}
    return {"data": {"id": report.id, "title": report.title, "report_type": report.report_type}}


@router.get("/latest/{report_type}")
async def get_latest_report(
    report_type: str,
    report_service: ReportService = Depends(get_report_service),
):
    return {"data": await report_service.get_latest_report(report_type)}


@router.get("/{report_id}/download")
async def download_report(
    report_id: int,
    fmt: str = Query("html"),
    report_service: ReportService = Depends(get_report_service),
):
    r = await report_service.get_report(report_id)
    if not r:
        return {"data": None, "error": "Report not found"}
    content = r.get("content_markdown") or r.get("summary") or "无内容"
    safe_title = r.get("title", "report")[:50]
    if fmt == "html":
        html = f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="UTF-8"><title>FundPilot Report</title>
<style>body{{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;max-width:800px;margin:auto;padding:20px;line-height:1.6;color:#212529}}
pre{{white-space:pre-wrap;background:#f8f9fa;padding:10px;border-radius:6px}}</style></head>
<body><h1>FundPilot Report</h1><pre>{content}</pre></body></html>"""
        return HTMLResponse(content=html, headers={"Content-Disposition": "attachment; filename=\"report.html\""})
    return PlainTextResponse(content=content, headers={"Content-Disposition": "attachment; filename=\"report.md\""})


@router.get("/{report_id}/pdf")
async def download_report_pdf(
    report_id: int,
    report_service: ReportService = Depends(get_report_service),
):
    """导出报告为 PDF 文件。"""
    r = await report_service.get_report(report_id)
    if not r:
        return {"data": None, "error": "Report not found"}
    pdf_bytes = export_pdf(r)
    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={"Content-Disposition": "attachment; filename=\"report.pdf\""},
    )


@router.get("/positions/csv")
async def download_positions_csv(user_id: int = Query(1)):
    """导出当前持仓为 CSV 文件。"""
    from src.core.container import container
    engine = await container.get_trading_engine()
    summary = await engine.get_portfolio_summary(user_id)
    csv_str = export_positions_csv(summary.positions)
    return StreamingResponse(
        iter([csv_str]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=\"positions.csv\""},
    )


import io  # noqa: E402
