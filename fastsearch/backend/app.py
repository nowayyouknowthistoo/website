"""FastAPI app: one JSON search endpoint + serves the static frontend."""
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Query
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles

from . import config, search


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    await search.aclose()


app = FastAPI(title="fastsearch", lifespan=lifespan)
FRONT = Path(__file__).resolve().parent.parent / "frontend"


@app.get("/api/health")
async def health():
    return {"ok": True, "ebay": config.ebay_ready(), "etsy": config.etsy_ready()}


@app.get("/api/search")
async def api_search(q: str = Query(""), limit: int = Query(50, ge=1, le=200),
                     newest: bool = Query(True), sources: str = Query("")):
    src = [s for s in sources.split(",") if s] or None
    return JSONResponse(await search.search(q, limit=limit, newest=newest, sources=src))


@app.get("/")
async def index():
    f = FRONT / "index.html"
    return FileResponse(f) if f.exists() else JSONResponse({"msg": "frontend not built yet"})


if FRONT.exists():
    app.mount("/static", StaticFiles(directory=FRONT), name="static")
