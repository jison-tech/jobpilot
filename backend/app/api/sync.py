from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import desc, func
from sqlalchemy.orm import Session

from app.config import settings
from app.db.database import get_db
from app.db.models import Job, SheetSyncQueue
from app.services.sheets_sync import enqueue_job_sync, flush_sync_queue, get_sync_provider

router = APIRouter(prefix="/api/sync", tags=["sync"])


@router.get("/status")
def sync_status(db: Session = Depends(get_db)):
    pending = db.query(func.count(SheetSyncQueue.id)).filter(SheetSyncQueue.status == "pending").scalar() or 0
    failed = db.query(func.count(SheetSyncQueue.id)).filter(SheetSyncQueue.status == "failed").scalar() or 0
    synced = db.query(func.count(SheetSyncQueue.id)).filter(SheetSyncQueue.status == "synced").scalar() or 0
    last = (
        db.query(SheetSyncQueue)
        .filter(SheetSyncQueue.status == "synced")
        .order_by(desc(SheetSyncQueue.synced_at))
        .first()
    )
    return {
        "backend": settings.SHEET_BACKEND,
        "configured": (
            bool(settings.SHEET_WEBHOOK_URL and settings.SHEET_WEBHOOK_SECRET)
            if settings.SHEET_BACKEND == "apps_script"
            else bool(settings.GOOGLE_SERVICE_ACCOUNT_JSON and settings.GOOGLE_SHEET_ID)
            if settings.SHEET_BACKEND == "gspread"
            else False
        ),
        "pending": pending,
        "failed": failed,
        "synced": synced,
        "last_synced_at": last.synced_at.isoformat() if (last and last.synced_at) else None,
        "last_error": (
            db.query(SheetSyncQueue)
            .filter(SheetSyncQueue.status == "failed")
            .order_by(desc(SheetSyncQueue.id))
            .first()
        ).last_error
        if failed > 0
        else "",
    }


@router.post("/flush")
def flush(db: Session = Depends(get_db)):
    return flush_sync_queue(db)


@router.post("/push-all")
def push_all(db: Session = Depends(get_db)):
    jobs = db.query(Job).all()
    for j in jobs:
        enqueue_job_sync(db, j)
    return flush_sync_queue(db)


@router.post("/test")
def test_connection():
    provider = get_sync_provider()
    ok, msg = provider.upsert_records([])
    return {"ok": ok, "message": msg}
