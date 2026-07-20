@echo off
set PYTHONPATH=C:\Users\Wu\fundpilot-ai
set DATABASE_URL=sqlite+aiosqlite:///C:\Users\Wu\fundpilot-ai\fundpilot.db
python -m uvicorn src.main:app --host 0.0.0.0 --port 8000
