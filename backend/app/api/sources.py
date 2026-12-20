from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.db.models import CompanySource, DiscoveryRun
from app.services.discovery.runner import fetch_for_source, run_discovery

router = APIRouter(prefix="/api/sources", tags=["sources"])


class SourceCreate(BaseModel):
    company_name: str
    ats_type: str  # greenhouse | lever | ashby | smartrecruiters | workable
    board_slug: str
    careers_url: str = ""
    enabled: bool = True


class SourceToggle(BaseModel):
    enabled: bool


class DiscoverRequest(BaseModel):
    include_remotive: bool = True
    include_email_alerts: bool = False


def _serialize_source(s: CompanySource) -> dict:
    return {
        "id": s.id,
        "company_name": s.company_name,
        "ats_type": s.ats_type,
        "board_slug": s.board_slug,
        "careers_url": s.careers_url,
        "enabled": s.enabled,
        "last_synced_at": s.last_synced_at.isoformat() if s.last_synced_at else None,
        "last_job_count": s.last_job_count,
        "last_error": s.last_error,
    }


@router.get("")
def list_sources(db: Session = Depends(get_db)):
    items = db.query(CompanySource).order_by(CompanySource.company_name.asc()).all()
    return {"items": [_serialize_source(s) for s in items]}


@router.post("")
def create_source(req: SourceCreate, db: Session = Depends(get_db)):
    allowed = {"greenhouse", "lever", "ashby", "smartrecruiters", "workable"}
    if req.ats_type.lower() not in allowed:
        raise HTTPException(status_code=400, detail=f"ATS type must be one of {sorted(allowed)}")
    existing = (
        db.query(CompanySource)
        .filter(CompanySource.ats_type == req.ats_type.lower(), CompanySource.board_slug == req.board_slug.strip())
        .first()
    )
    if existing:
        raise HTTPException(status_code=409, detail="This company board already exists.")
    src = CompanySource(
        company_name=req.company_name.strip(),
        ats_type=req.ats_type.lower(),
        board_slug=req.board_slug.strip(),
        careers_url=req.careers_url.strip(),
        enabled=req.enabled,
    )
    db.add(src)
    db.commit()
    db.refresh(src)
    return _serialize_source(src)


@router.patch("/{source_id}")
def toggle_source(source_id: int, req: SourceToggle, db: Session = Depends(get_db)):
    src = db.query(CompanySource).filter(CompanySource.id == source_id).first()
    if not src:
        raise HTTPException(status_code=404, detail="Source not found")
    src.enabled = req.enabled
    db.commit()
    db.refresh(src)
    return _serialize_source(src)


@router.delete("/{source_id}")
def delete_source(source_id: int, db: Session = Depends(get_db)):
    src = db.query(CompanySource).filter(CompanySource.id == source_id).first()
    if not src:
        raise HTTPException(status_code=404, detail="Source not found")
    db.delete(src)
    db.commit()
    return {"ok": True}


@router.post("/{source_id}/test")
async def test_source(source_id: int, db: Session = Depends(get_db)):
    src = db.query(CompanySource).filter(CompanySource.id == source_id).first()
    if not src:
        raise HTTPException(status_code=404, detail="Source not found")
    try:
        jobs = await fetch_for_source(src)
        return {"ok": True, "count": len(jobs), "sample": [j.title for j in jobs[:5]]}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


@router.post("/discover")
async def trigger_discovery(req: DiscoverRequest = DiscoverRequest(), db: Session = Depends(get_db)):
    run = await run_discovery(
        db,
        include_remotive=req.include_remotive,
        include_email_alerts=req.include_email_alerts,
    )
    return {
        "id": run.id,
        "sources_checked": run.sources_checked,
        "raw_found": run.raw_found,
        "duplicates_skipped": run.duplicates_skipped,
        "filtered_out": run.filtered_out,
        "new_saved": run.new_saved,
        "errors": json.loads(run.errors_json or "[]"),
        "finished_at": run.finished_at.isoformat() if run.finished_at else None,
    }


@router.get("/runs")
def list_runs(db: Session = Depends(get_db)):
    runs = db.query(DiscoveryRun).order_by(desc(DiscoveryRun.started_at)).limit(20).all()
    return {
        "items": [
            {
                "id": r.id,
                "started_at": r.started_at.isoformat() if r.started_at else None,
                "finished_at": r.finished_at.isoformat() if r.finished_at else None,
                "sources_checked": r.sources_checked,
                "raw_found": r.raw_found,
                "duplicates_skipped": r.duplicates_skipped,
                "filtered_out": r.filtered_out,
                "new_saved": r.new_saved,
                "errors": json.loads(r.errors_json or "[]"),
            }
            for r in runs
        ]
    }
