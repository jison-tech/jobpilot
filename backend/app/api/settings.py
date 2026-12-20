from __future__ import annotations

import json

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.config import settings
from app.db.database import get_db
from app.db.models import AppSetting
from app.services.gemini_client import GeminiService

router = APIRouter(prefix="/api/settings", tags=["settings"])

EDITABLE_KEYS = {
    "target_cities",
    "target_roles",
    "grad_year",
    "max_yoe",
    "allow_remote_india",
    "min_shortlist_score",
    "gemini_model_fast",
    "gemini_model_tailor",
}


class SettingsPatch(BaseModel):
    values: dict


@router.get("")
def get_settings(db: Session = Depends(get_db)):
    rows = db.query(AppSetting).all()
    stored = {}
    for r in rows:
        try:
            stored[r.key] = json.loads(r.value_json)
        except json.JSONDecodeError:
            stored[r.key] = r.value_json
    return {
        "values": stored,
        "gemini_configured": bool(settings.GEMINI_API_KEY),
        "sheet_backend": settings.SHEET_BACKEND,
        "sheet_webhook_configured": bool(settings.SHEET_WEBHOOK_URL and settings.SHEET_WEBHOOK_SECRET),
        "imap_configured": bool(settings.IMAP_USER and settings.IMAP_APP_PASSWORD),
        "playwright_headless": settings.PLAYWRIGHT_HEADLESS,
    }


@router.patch("")
def update_settings(req: SettingsPatch, db: Session = Depends(get_db)):
    updated = {}
    for k, v in req.values.items():
        if k not in EDITABLE_KEYS:
            continue
        row = db.query(AppSetting).filter(AppSetting.key == k).first()
        if row:
            row.value_json = json.dumps(v)
        else:
            db.add(AppSetting(key=k, value_json=json.dumps(v)))
        updated[k] = v
    db.commit()
    return {"ok": True, "updated": updated}


@router.post("/test-gemini")
def test_gemini(db: Session = Depends(get_db)):
    row = db.query(AppSetting).filter(AppSetting.key == "gemini_model_fast").first()
    model = json.loads(row.value_json) if row else settings.GEMINI_MODEL_FAST
    return GeminiService().ping(model=model)
