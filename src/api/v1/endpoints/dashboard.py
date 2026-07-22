from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import HTMLResponse

router = APIRouter(tags=["Dashboard"])

HERE = Path(__file__).resolve().parent
TEMPLATES_DIR = HERE.parent / "templates"


@router.get("/dashboard", response_class=HTMLResponse, include_in_schema=False)
async def get_dashboard():
    html = (TEMPLATES_DIR / "dashboard.html").read_text(encoding="utf-8")
    from fastapi.responses import HTMLResponse as Resp
    return Resp(content=html, headers={"Cache-Control": "no-cache, no-store, must-revalidate"})
