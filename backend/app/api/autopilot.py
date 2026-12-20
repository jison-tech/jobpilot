from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.services.autopilot import get_status, run_autopilot_cycle, update_schedule

router = APIRouter(prefix="/api/autopilot", tags=["autopilot"])


class AutopilotRunRequest(BaseModel):
    max_analyze: int = Field(default=20, ge=1, le=100)
    max_tailor: int = Field(default=10, ge=0, le=50)
    max_prepare: int = Field(default=5, ge=0, le=20)
    auto_prepare_forms: bool = False


class AutopilotScheduleRequest(BaseModel):
    schedule_enabled: bool
    interval_hours: int = Field(default=12, ge=1, le=168)
    auto_prepare_forms: bool = False


@router.get("/status")
def status():
    return get_status()


@router.post("/run")
async def run_now(req: AutopilotRunRequest = AutopilotRunRequest()):
    return await run_autopilot_cycle(
        max_analyze=req.max_analyze,
        max_tailor=req.max_tailor,
        max_prepare=req.max_prepare,
        auto_prepare_forms=req.auto_prepare_forms,
    )


@router.patch("/schedule")
def configure_schedule(req: AutopilotScheduleRequest, db: Session = Depends(get_db)):
    return update_schedule(
        db,
        enabled=req.schedule_enabled,
        interval_hours=req.interval_hours,
        auto_prepare_forms=req.auto_prepare_forms,
    )
