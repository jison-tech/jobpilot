from __future__ import annotations

import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import desc, func, or_
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.db.models import AppSetting, ApplicationDraft, Job, MasterProfile, StatusHistory
from app.schemas.job import BulkStatusUpdate, JobImportRequest, JobNotesUpdate, JobStatusUpdate
from app.schemas.profile import MasterProfileData
from app.services.analyzer import analyze_job_against_profile
from app.services.discovery.runner import get_runtime_filter_settings, ingest_discovered_jobs
from app.services.discovery.url_importer import import_job_from_url
from app.services.gemini_client import GeminiNotConfiguredError
from app.services.policy import get_policy_mode
from app.services.sheets_sync import enqueue_job_sync

router = APIRouter(prefix="/api/jobs", tags=["jobs"])


def _serialize_job(job: Job, include_jd: bool = False) -> dict:
    analysis = {}
    if job.analysis_json:
        try:
            analysis = json.loads(job.analysis_json)
        except json.JSONDecodeError:
            analysis = {}

    latest_resume = job.resumes[0] if job.resumes else None
    latest_draft = job.drafts[0] if job.drafts else None

    data = {
        "id": job.id,
        "canonical_url": job.canonical_url,
        "apply_url": job.apply_url,
        "ats_type": job.ats_type,
        "ats_job_id": job.ats_job_id,
        "policy_mode": job.policy_mode,
        "title": job.title,
        "company": job.company,
        "location": job.location,
        "work_mode": job.work_mode,
        "source_name": job.source_name,
        "department": job.department,
        "role_category": job.role_category,
        "eligibility_status": job.eligibility_status,
        "eligibility_notes": job.eligibility_notes,
        "match_score": job.match_score,
        "analysis": analysis,
        "status": job.status,
        "notes": job.notes,
        "discovered_at": job.discovered_at.isoformat() if job.discovered_at else None,
        "applied_at": job.applied_at.isoformat() if job.applied_at else None,
        "latest_resume": {
            "id": latest_resume.id,
            "pdf_filename": latest_resume.pdf_filename,
            "pdf_url": f"/files/resumes/{latest_resume.pdf_filename}" if latest_resume.pdf_filename else "",
            "is_grounded_ok": latest_resume.is_grounded_ok,
            "warnings_count": len(json.loads(latest_resume.grounding_warnings_json or "[]")),
            "created_at": latest_resume.created_at.isoformat() if latest_resume.created_at else None,
        }
        if latest_resume
        else None,
        "latest_draft": {
            "id": latest_draft.id,
            "status": latest_draft.status,
        }
        if latest_draft
        else None,
    }
    if include_jd:
        data["jd_raw"] = job.jd_raw
    return data


@router.get("/stats")
def get_stats(db: Session = Depends(get_db)):
    rows = db.query(Job.status, func.count(Job.id)).group_by(Job.status).all()
    counts = {s: c for s, c in rows}
    awaiting = (
        db.query(func.count(ApplicationDraft.id))
        .filter(ApplicationDraft.status.in_(["awaiting_approval", "needs_manual_action"]))
        .scalar()
        or 0
    )
    return {
        "discovered": counts.get("discovered", 0),
        "shortlisted": counts.get("shortlisted", 0),
        "applying": counts.get("applying", 0),
        "applied": counts.get("applied", 0),
        "rejected": counts.get("rejected", 0),
        "interview": counts.get("interview", 0),
        "archived": counts.get("archived", 0),
        "total": sum(counts.values()),
        "awaiting_approval": awaiting,
    }


@router.get("")
def list_jobs(
    status: str | None = Query(default=None),
    search: str | None = Query(default=None),
    city: str | None = Query(default=None),
    role: str | None = Query(default=None),
    min_score: int | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    q = db.query(Job)
    if status and status != "all":
        q = q.filter(Job.status == status)
    if search:
        like = f"%{search.strip()}%"
        q = q.filter(or_(Job.title.ilike(like), Job.company.ilike(like), Job.location.ilike(like)))
    if city and city != "all":
        c = city.strip().lower()
        if c == "bengaluru":
            q = q.filter(or_(Job.location.ilike("%bengaluru%"), Job.location.ilike("%bangalore%")))
        else:
            q = q.filter(Job.location.ilike(f"%{city.strip()}%"))
    if role and role != "all":
        q = q.filter(Job.role_category == role)
    if min_score is not None:
        q = q.filter(Job.match_score >= min_score)

    total = q.count()
    items = (
        q.order_by(desc(Job.match_score), desc(Job.discovered_at))
        .offset(offset)
        .limit(limit)
        .all()
    )
    return {"total": total, "items": [_serialize_job(j) for j in items]}


@router.get("/{job_id}")
def get_job(job_id: int, db: Session = Depends(get_db)):
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    history = (
        db.query(StatusHistory)
        .filter(StatusHistory.job_id == job_id)
        .order_by(desc(StatusHistory.created_at))
        .all()
    )
    res = _serialize_job(job, include_jd=True)
    res["history"] = [
        {
            "from_status": h.from_status,
            "to_status": h.to_status,
            "reason": h.reason,
            "created_at": h.created_at.isoformat() if h.created_at else None,
        }
        for h in history
    ]
    return res


@router.post("/import-url")
async def import_url(req: JobImportRequest, db: Session = Depends(get_db)):
    if not req.url.strip().startswith(("http://", "https://")):
        raise HTTPException(status_code=400, detail="Please enter a valid http/https job URL.")
    if get_policy_mode(req.url) == "manual_only":
        raise HTTPException(
            status_code=400,
            detail="Restricted portals (LinkedIn, Naukri, Indeed, Internshala, Wellfound, Glassdoor, etc.) are excluded. Use a direct company career page or supported ATS URL (Greenhouse, Lever, Ashby, SmartRecruiters, Workable).",
        )
    dto = await import_job_from_url(
        url=req.url,
        title_override=req.title,
        company_override=req.company,
        location_override=req.location,
        jd_override=req.jd_text,
    )
    flt_settings = get_runtime_filter_settings(db)
    dups, _filtered, saved, created = ingest_discovered_jobs(db, [dto], flt_settings, bypass_filters=True)
    if dups > 0 and not created:
        return {"ok": False, "duplicate": True, "message": "Duplicate job already exists in your tracker."}
    job = created[0]
    enqueue_job_sync(db, job)
    return {"ok": True, "duplicate": False, "job": _serialize_job(job, include_jd=True)}


@router.post("/{job_id}/analyze")
def analyze_job(job_id: int, db: Session = Depends(get_db)):
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    mp = db.query(MasterProfile).order_by(desc(MasterProfile.version)).first()
    if not mp:
        raise HTTPException(status_code=400, detail="Upload your resume in Master Profile first.")

    profile = MasterProfileData.model_validate(json.loads(mp.profile_json))
    flt = get_runtime_filter_settings(db)
    model_row = db.query(AppSetting).filter(AppSetting.key == "gemini_model_fast").first()
    model_name = json.loads(model_row.value_json) if model_row else None

    try:
        result = analyze_job_against_profile(
            title=job.title,
            company=job.company,
            location=job.location,
            jd_raw=job.jd_raw,
            profile=profile,
            grad_year=flt["grad_year"],
            max_yoe=flt["max_yoe"],
            model=model_name,
        )
    except GeminiNotConfiguredError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Gemini analysis failed: {exc}")

    job.match_score = float(result.match_score)
    job.role_category = result.role_category or job.role_category
    job.eligibility_status = result.eligibility_status
    job.eligibility_notes = result.eligibility_reason
    job.analysis_json = result.model_dump_json()

    # Auto-shortlist strong eligible matches
    if (
        job.status == "discovered"
        and result.match_score >= flt["min_shortlist_score"]
        and result.eligibility_status != "ineligible"
    ):
        job.status = "shortlisted"
        db.add(
            StatusHistory(
                job_id=job.id,
                from_status="discovered",
                to_status="shortlisted",
                reason=f"Auto-shortlisted by Gemini (score {result.match_score})",
            )
        )

    db.commit()
    db.refresh(job)
    enqueue_job_sync(db, job)
    return _serialize_job(job, include_jd=True)


@router.patch("/{job_id}/status")
def update_job_status(job_id: int, req: JobStatusUpdate, db: Session = Depends(get_db)):
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    old = job.status
    job.status = req.status
    if req.notes is not None:
        job.notes = req.notes
    if req.status == "applied" and job.applied_at is None:
        job.applied_at = datetime.now(timezone.utc)
    db.add(
        StatusHistory(
            job_id=job.id,
            from_status=old,
            to_status=req.status,
            reason=req.reason or "Updated from dashboard",
        )
    )
    db.commit()
    db.refresh(job)
    enqueue_job_sync(db, job)
    return _serialize_job(job)


@router.patch("/{job_id}/notes")
def update_notes(job_id: int, req: JobNotesUpdate, db: Session = Depends(get_db)):
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    job.notes = req.notes
    db.commit()
    db.refresh(job)
    enqueue_job_sync(db, job)
    return {"ok": True, "notes": job.notes}


@router.post("/bulk-status")
def bulk_status(req: BulkStatusUpdate, db: Session = Depends(get_db)):
    updated = 0
    for jid in req.job_ids:
        job = db.query(Job).filter(Job.id == jid).first()
        if not job:
            continue
        old = job.status
        job.status = req.status
        if req.status == "applied" and job.applied_at is None:
            job.applied_at = datetime.now(timezone.utc)
        db.add(StatusHistory(job_id=job.id, from_status=old, to_status=req.status, reason="Bulk action"))
        db.commit()
        enqueue_job_sync(db, job)
        updated += 1
    return {"ok": True, "updated": updated}


@router.delete("/{job_id}")
def delete_job(job_id: int, db: Session = Depends(get_db)):
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    db.delete(job)
    db.commit()
    return {"ok": True}
