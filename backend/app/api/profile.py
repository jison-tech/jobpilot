from __future__ import annotations

import json
import re
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.config import RESUMES_DIR
from app.db.database import get_db
from app.db.models import AppSetting, MasterProfile
from app.schemas.profile import MasterProfileData, MasterProfileUpdate
from app.services.gemini_client import GeminiNotConfiguredError
from app.services.resume_parser import extract_text_from_resume_bytes, parse_resume_to_profile

router = APIRouter(prefix="/api/profile", tags=["profile"])


def _serialize(mp: MasterProfile) -> dict:
    return {
        "id": mp.id,
        "version": mp.version,
        "profile": json.loads(mp.profile_json),
        "source_filename": mp.source_filename,
        "is_verified_by_user": mp.is_verified_by_user,
        "updated_at": mp.updated_at.isoformat() if mp.updated_at else None,
    }


@router.get("")
def get_profile(db: Session = Depends(get_db)):
    mp = db.query(MasterProfile).order_by(desc(MasterProfile.version)).first()
    if not mp:
        return {"exists": False, "profile": MasterProfileData().model_dump(), "is_verified_by_user": False}
    data = _serialize(mp)
    data["exists"] = True
    return data


@router.put("")
def save_profile(req: MasterProfileUpdate, db: Session = Depends(get_db)):
    latest = db.query(MasterProfile).order_by(desc(MasterProfile.version)).first()
    if latest:
        latest.profile_json = req.profile.model_dump_json()
        latest.is_verified_by_user = req.is_verified_by_user
        db.commit()
        db.refresh(latest)
        res = _serialize(latest)
        res["exists"] = True
        return res

    mp = MasterProfile(
        version=1,
        profile_json=req.profile.model_dump_json(),
        is_verified_by_user=req.is_verified_by_user,
    )
    db.add(mp)
    db.commit()
    db.refresh(mp)
    res = _serialize(mp)
    res["exists"] = True
    return res


@router.post("/upload-resume")
async def upload_resume(file: UploadFile = File(...), db: Session = Depends(get_db)):
    filename = file.filename or "resume.pdf"
    ext = Path(filename).suffix.lower()
    if ext not in (".pdf", ".docx", ".doc", ".txt", ".md"):
        raise HTTPException(status_code=400, detail="Supported formats: PDF, DOCX, TXT, MD.")

    content = await file.read()
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Resume file must be under 10 MB.")

    safe_name = re.sub(r"[^a-zA-Z0-9._-]+", "_", filename)
    saved_path = RESUMES_DIR / f"master_{safe_name}"
    saved_path.write_bytes(content)

    try:
        raw_text = extract_text_from_resume_bytes(filename, content)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Could not read resume text: {exc}")

    model_row = db.query(AppSetting).filter(AppSetting.key == "gemini_model_fast").first()
    model_name = json.loads(model_row.value_json) if model_row else None

    try:
        parsed = parse_resume_to_profile(raw_text, model=model_name)
    except GeminiNotConfiguredError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Gemini resume parsing failed: {exc}")

    latest = db.query(MasterProfile).order_by(desc(MasterProfile.version)).first()
    next_version = (latest.version + 1) if latest else 1
    mp = MasterProfile(
        version=next_version,
        profile_json=parsed.model_dump_json(),
        raw_resume_text=raw_text[:30000],
        source_filename=filename,
        source_file_path=str(saved_path),
        is_verified_by_user=False,
    )
    db.add(mp)
    db.commit()
    db.refresh(mp)
    res = _serialize(mp)
    res["exists"] = True
    return res
