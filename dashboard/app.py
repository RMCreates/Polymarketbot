from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from pathlib import Path
from db.engine import AsyncSessionLocal
from dashboard.api import get_trades_with_signals, get_system_status, get_learning_summary

app = FastAPI(title="Polymarket Bot Dashboard", docs_url=None, redoc_url=None)
templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))

@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    async with AsyncSessionLocal() as session:
        trades = await get_trades_with_signals(session)
    return templates.TemplateResponse("trades.html", {"request": request, "trades": trades})

@app.get("/trades", response_class=HTMLResponse)
async def trades_page(request: Request):
    async with AsyncSessionLocal() as session:
        trades = await get_trades_with_signals(session)
    return templates.TemplateResponse("trades.html", {"request": request, "trades": trades})

@app.get("/system", response_class=HTMLResponse)
async def system_page(request: Request):
    async with AsyncSessionLocal() as session:
        status = await get_system_status(session)
    return templates.TemplateResponse("system.html", {"request": request, "status": status})

@app.get("/learning", response_class=HTMLResponse)
async def learning_page(request: Request):
    async with AsyncSessionLocal() as session:
        summary = await get_learning_summary(session)
    return templates.TemplateResponse("learning.html", {"request": request, "summary": summary})

@app.get("/api/status")
async def api_status():
    async with AsyncSessionLocal() as session:
        return await get_system_status(session)

@app.get("/api/trades")
async def api_trades():
    async with AsyncSessionLocal() as session:
        return await get_trades_with_signals(session, limit=50)

@app.get("/api/learning")
async def api_learning():
    async with AsyncSessionLocal() as session:
        return await get_learning_summary(session)
