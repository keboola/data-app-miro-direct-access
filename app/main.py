"""FastAPI entrypoint.

POST / returns 200 to satisfy the Keboola startup probe.
GET / serves the SPA shell; static files mounted at /static/*.
"""
from pathlib import Path
from fastapi import FastAPI
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles

from app.api import crashes as crashes_api
from app.api import stats as stats_api

STATIC_DIR = Path(__file__).parent / "static"

app = FastAPI(title="MVC Crashes Data App")

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

app.include_router(crashes_api.router)
app.include_router(stats_api.router)


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.post("/", include_in_schema=False)
def startup_probe() -> PlainTextResponse:
    return PlainTextResponse("ok", status_code=200)


@app.get("/healthz", include_in_schema=False)
def healthz() -> dict[str, str]:
    return {"status": "ok"}
