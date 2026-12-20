from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.db.models import AppSetting, Job, MasterProfile, ResumeVariant
from app.schemas.profile import MasterProfileData
from app.schemas.resume import GenerateResumeRequest
from app.services.gemini_client import GeminiNotConfiguredError
from app.services.sheets_sync import enqueue_job_sync
from app.services.tailor import (
    build_pdf_filename,
    get_pdf_output_path,
    render_pdf_from_html_sync,
    render_resume_html,
    tailor_resume_with_gemini,
    verify_grounding,
)

router = APIRouter(prefix="/api/resumes", tags=["resumes"])


def _serialize_variant(rv: ResumeVariant) -> dict:
    return {
        "id": rv.id,
        "job_id": rv.job_id,
        "profile_version": rv.profile_version,
        "pdf_filename": rv.pdf_filename,
        "pdf_url": f"/files/resumes/{rv.pdf_filename}" if rv.pdf_filename else "",
        "is_grounded_ok": rv.is_grounded_ok,
        "warnings": json.loads(rv.grounding_warnings_json or "[]"),
        "diff": json.loads(rv.diff_json or "{}"),
        "tailored": json.loads(rv.tailored_json or "{}"),
        "created_at": rv.created_at.isoformat() if rv.created_at else None,
    }


@router.get("/job/{job_id}")
def list_job_resumes(job_id: int, db: Session = Depends(get_db)):
    items = (
        db.query(ResumeVariant)
        .filter(ResumeVariant.job_id == job_id)
        .order_by(desc(ResumeVariant.created_at))
        .all()
    )
    return {"items": [_serialize_variant(r) for r in items]}


@router.post("/job/{job_id}/generate")
async def generate_tailored_resume(
    job_id: int,
    req: GenerateResumeRequest = GenerateResumeRequest(),
    db: Session = Depends(get_db),
):
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    mp = db.query(MasterProfile).order_by(desc(MasterProfile.version)).first()
    if not mp:
        raise HTTPException(status_code=400, detail="Please upload your resume in Master Profile first.")
    if not mp.is_verified_by_user:
        raise HTTPException(
            status_code=400,
            detail="Please review and click 'Confirm & Lock Master Profile' before generating tailored resumes.",
        )

    profile = MasterProfileData.model_validate(json.loads(mp.profile_json))
    key = "gemini_model_tailor" if req.use_pro_model else "gemini_model_fast"
    model_row = db.query(AppSetting).filter(AppSetting.key == key).first()
    model_name = json.loads(model_row.value_json) if model_row else None

    try:
        tailored = await asyncio.to_thread(
            tailor_resume_with_gemini,
            profile,
            job.title,
            job.company,
            job.jd_raw,
            model_name,
        )
    except GeminiNotConfiguredError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Gemini resume tailoring failed: {exc}")

    is_ok, warnings, diff_json = verify_grounding(profile, tailored)
    html = render_resume_html(profile, tailored)
    pdf_filename = build_pdf_filename(job.company, job.title, job.id)
    out_path = get_pdf_output_path(pdf_filename)

    try:
        await asyncio.to_thread(render_pdf_from_html_sync, html, out_path)
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"PDF rendering failed (ensure Playwright Chromium is installed via 'playwright install chromium'): {exc}",
        )

    rv = ResumeVariant(
        job_id=job.id,
        profile_version=mp.version,
        tailored_json=tailored.model_dump_json(),
        diff_json=json.dumps(diff_json),
        grounding_warnings_json=json.dumps(warnings),
        is_grounded_ok=is_ok,
        pdf_path=str(out_path),
        pdf_filename=pdf_filename,
    )
    db.add(rv)
    db.commit()
    db.refresh(rv)
    enqueue_job_sync(db, job)
    return _serialize_variant(rv)
