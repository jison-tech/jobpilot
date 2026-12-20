from __future__ import annotations

import asyncio
import json
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.db.models import ApplicationDraft, Job, MasterProfile, ResumeVariant
from app.schemas.application import (
    ApproveSubmitRequest,
    DraftFieldsUpdateRequest,
    PrepareApplicationRequest,
)
from app.schemas.profile import MasterProfileData
from app.services.browser.session_manager import playwright_worker
from app.services.browser.submitter import (
    ApprovalRequiredError,
    execute_submit,
    issue_approval_token,
)
from app.services.policy import get_policy_mode
from app.services.sheets_sync import enqueue_job_sync

router = APIRouter(prefix="/api/applications", tags=["applications"])


def _serialize_draft(d: ApplicationDraft) -> dict:
    shot_name = Path(d.screenshot_path).name if d.screenshot_path else ""
    conf_name = Path(d.confirmation_screenshot_path).name if d.confirmation_screenshot_path else ""
    rv = d.resume_variant
    job = d.job
    return {
        "id": d.id,
        "job_id": d.job_id,
        "job_title": job.title if job else "",
        "company": job.company if job else "",
        "location": job.location if job else "",
        "match_score": job.match_score if job else None,
        "status": d.status,
        "form_url": d.form_url,
        "ats_type": d.ats_type,
        "fields": json.loads(d.form_fields_json or "[]"),
        "uncertain_fields": json.loads(d.uncertain_fields_json or "[]"),
        "screenshot_url": f"/files/screenshots/{shot_name}" if shot_name else "",
        "confirmation_screenshot_url": f"/files/screenshots/{conf_name}" if conf_name else "",
        "resume_variant": {
            "id": rv.id,
            "pdf_filename": rv.pdf_filename,
            "pdf_url": f"/files/resumes/{rv.pdf_filename}" if rv.pdf_filename else "",
            "is_grounded_ok": rv.is_grounded_ok,
        }
        if rv
        else None,
        "error_message": d.error_message,
        "approved_at": d.approved_at.isoformat() if d.approved_at else None,
        "submitted_at": d.submitted_at.isoformat() if d.submitted_at else None,
        "expires_at": d.expires_at.isoformat() if d.expires_at else None,
        "created_at": d.created_at.isoformat() if d.created_at else None,
    }


@router.get("/drafts")
def list_drafts(status: str | None = None, db: Session = Depends(get_db)):
    q = db.query(ApplicationDraft)
    if status and status != "all":
        q = q.filter(ApplicationDraft.status == status)
    items = q.order_by(desc(ApplicationDraft.created_at)).limit(100).all()
    return {"items": [_serialize_draft(d) for d in items]}


@router.post("/prepare")
async def prepare_application(req: PrepareApplicationRequest, db: Session = Depends(get_db)):
    job = db.query(Job).filter(Job.id == req.job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    if job.status == "applied":
        raise HTTPException(status_code=400, detail="Duplicate prevention: this job is already marked Applied.")

    policy = get_policy_mode(job.apply_url or job.canonical_url)
    if policy == "manual_only":
        raise HTTPException(
            status_code=400,
            detail="This portal restricts automated form filling. Apply manually using your generated tailored resume PDF.",
        )

    mp = db.query(MasterProfile).order_by(desc(MasterProfile.version)).first()
    if not mp or not mp.is_verified_by_user:
        raise HTTPException(
            status_code=400,
            detail="Please upload, review, and lock your Master Profile before preparing applications.",
        )

    rv: ResumeVariant | None = None
    if req.resume_variant_id:
        rv = db.query(ResumeVariant).filter(ResumeVariant.id == req.resume_variant_id).first()
    elif job.resumes:
        rv = job.resumes[0]

    if rv and not rv.is_grounded_ok and not req.allow_ungrounded_override:
        raise HTTPException(
            status_code=400,
            detail="Latest tailored resume has grounding warnings. Review it first or regenerate before applying.",
        )

    profile = MasterProfileData.model_validate(json.loads(mp.profile_json))
    form_url = job.apply_url or job.canonical_url
    pdf_path = Path(rv.pdf_path) if (rv and rv.pdf_path) else None

    draft = ApplicationDraft(
        job_id=job.id,
        resume_variant_id=rv.id if rv else None,
        status="preparing",
        form_url=form_url,
        ats_type=job.ats_type,
    )
    db.add(draft)
    db.commit()
    db.refresh(draft)

    try:
        result = await asyncio.to_thread(
            playwright_worker.prepare_draft,
            draft.id,
            form_url,
            job.ats_type,
            profile,
            pdf_path,
        )
        draft.status = result["status"]
        draft.error_message = result.get("error", "")
        draft.form_fields_json = json.dumps(result.get("fields", []))
        draft.uncertain_fields_json = json.dumps(result.get("uncertain", []))
        draft.screenshot_path = result.get("screenshot_path", "")
        draft.expires_at = result.get("expires_at")
        db.commit()
        db.refresh(draft)
        enqueue_job_sync(db, job)
    except Exception as exc:
        draft.status = "failed"
        draft.error_message = str(exc)
        db.commit()
        raise HTTPException(status_code=500, detail=f"Browser preparation failed: {exc}")

    return _serialize_draft(draft)


@router.patch("/drafts/{draft_id}/fields")
def update_draft_fields(draft_id: int, req: DraftFieldsUpdateRequest, db: Session = Depends(get_db)):
    draft = db.query(ApplicationDraft).filter(ApplicationDraft.id == draft_id).first()
    if not draft:
        raise HTTPException(status_code=404, detail="Draft not found")
    draft.form_fields_json = json.dumps([f.model_dump() for f in req.fields])
    draft.uncertain_fields_json = json.dumps([f.model_dump() for f in req.fields if f.is_uncertain and not f.value.strip()])
    db.commit()
    db.refresh(draft)
    return _serialize_draft(draft)


@router.post("/drafts/{draft_id}/approve-and-submit")
async def approve_and_submit(draft_id: int, req: ApproveSubmitRequest, db: Session = Depends(get_db)):
    if not req.confirm_approval:
        raise HTTPException(status_code=403, detail="Explicit confirmation checkbox/flag is required before submission.")

    draft = db.query(ApplicationDraft).filter(ApplicationDraft.id == draft_id).first()
    if not draft:
        raise HTTPException(status_code=404, detail="Draft not found")

    if req.fields is not None:
        draft.form_fields_json = json.dumps([f.model_dump() for f in req.fields])
        db.commit()

    try:
        token = issue_approval_token(db, draft)
        res = await asyncio.to_thread(execute_submit, db, draft.id, token)
    except ApprovalRequiredError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Submission failed: {exc}")

    db.refresh(draft)
    return {"result": res, "draft": _serialize_draft(draft)}


@router.post("/drafts/{draft_id}/open-browser")
async def open_browser(draft_id: int, db: Session = Depends(get_db)):
    draft = db.query(ApplicationDraft).filter(ApplicationDraft.id == draft_id).first()
    if not draft:
        raise HTTPException(status_code=404, detail="Draft not found")
    res = await asyncio.to_thread(playwright_worker.bring_to_front, draft.id, draft.form_url)
    return res


@router.post("/drafts/{draft_id}/discard")
async def discard_draft(draft_id: int, db: Session = Depends(get_db)):
    draft = db.query(ApplicationDraft).filter(ApplicationDraft.id == draft_id).first()
    if not draft:
        raise HTTPException(status_code=404, detail="Draft not found")
    draft.status = "discarded"
    draft.approval_token = None
    db.commit()
    await asyncio.to_thread(playwright_worker.close_session, draft.id)
    return {"ok": True}
