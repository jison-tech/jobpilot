from __future__ import annotations

import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from app.api import applications, autopilot, jobs, profile, resumes, sources, sync
from app.api import settings as settings_api
from app.config import RESUMES_DIR, SCREENSHOTS_DIR, settings
from app.db.database import engine, init_db
from app.logging_config import setup_logging
from app.services.autopilot import load_autopilot_settings

logger = setup_logging()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    load_autopilot_settings()
    logger.info("Started %s (gemini_configured=%s, sheet_backend=%s)", settings.APP_NAME, bool(settings.GEMINI_API_KEY), settings.SHEET_BACKEND)
    yield
    logger.info("Shutting down %s", settings.APP_NAME)


app = FastAPI(title=settings.APP_NAME, version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_context_middleware(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
    request.state.request_id = request_id
    start = time.perf_counter()
    response = await call_next(request)
    elapsed_ms = (time.perf_counter() - start) * 1000
    response.headers["X-Request-ID"] = request_id
    if not request.url.path.startswith("/files/"):
        logger.info("%s %s -> %s (%.1fms) [rid=%s]", request.method, request.url.path, response.status_code, elapsed_ms, request_id)
    return response


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    rid = getattr(request.state, "request_id", "unknown")
    logger.exception("Unhandled error on %s %s [rid=%s]: %s", request.method, request.url.path, rid, exc)
    return JSONResponse(
        status_code=500,
        content={
            "detail": "Internal server error. Check backend/data/logs/jobpilot.log for details.",
            "request_id": rid,
        },
    )


# Local static mounts for generated tailored resume PDFs & approval screenshots
app.mount("/files/resumes", StaticFiles(directory=str(RESUMES_DIR)), name="resumes")
app.mount("/files/screenshots", StaticFiles(directory=str(SCREENSHOTS_DIR)), name="screenshots")

app.include_router(jobs.router)
app.include_router(profile.router)
app.include_router(resumes.router)
app.include_router(applications.router)
app.include_router(sources.router)
app.include_router(autopilot.router)
app.include_router(sync.router)
app.include_router(settings_api.router)


@app.get("/api/health")
def health():
    db_ok = True
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception:
        db_ok = False
    return {
        "ok": db_ok,
        "db_ok": db_ok,
        "app": settings.APP_NAME,
        "gemini_configured": bool(settings.GEMINI_API_KEY),
        "sheet_backend": settings.SHEET_BACKEND,
    }
