from __future__ import annotations

import asyncio
import json
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.db.database import SessionLocal
from app.db.models import (
    AppSetting,
    ApplicationDraft,
    Job,
    MasterProfile,
    ResumeVariant,
    StatusHistory,
)
from app.schemas.profile import MasterProfileData
from app.services.analyzer import analyze_job_against_profile
from app.services.browser.session_manager import playwright_worker
from app.services.discovery.runner import get_runtime_filter_settings, run_discovery
from app.services.policy import get_policy_mode
from app.services.sheets_sync import enqueue_job_sync, flush_sync_queue
from app.services.tailor import (
    build_pdf_filename,
    get_pdf_output_path,
    render_pdf_from_html_sync,
    render_resume_html,
    tailor_resume_with_gemini,
    verify_grounding,
)


@dataclass
class AutopilotState:
    running: bool = False
    schedule_enabled: bool = False
    interval_hours: int = 12
    auto_prepare_forms: bool = False
    last_started_at: str | None = None
    last_finished_at: str | None = None
    next_run_at: str | None = None
    last_summary: dict = field(default_factory=dict)
    last_error: str = ""
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)
    _stop_event: threading.Event = field(default_factory=threading.Event, repr=False)
    _thread: threading.Thread | None = field(default=None, repr=False)


state = AutopilotState()


def _get_setting(db: Session, key: str, default):
    row = db.query(AppSetting).filter(AppSetting.key == key).first()
    if not row:
        return default
    try:
        return json.loads(row.value_json)
    except json.JSONDecodeError:
        return default


def _save_setting(db: Session, key: str, value) -> None:
    row = db.query(AppSetting).filter(AppSetting.key == key).first()
    if row:
        row.value_json = json.dumps(value)
    else:
        db.add(AppSetting(key=key, value_json=json.dumps(value)))
    db.commit()


def load_autopilot_settings() -> None:
    with SessionLocal() as db:
        state.schedule_enabled = bool(_get_setting(db, "autopilot_enabled", False))
        state.interval_hours = max(1, int(_get_setting(db, "autopilot_interval_hours", 12)))
        state.auto_prepare_forms = bool(_get_setting(db, "autopilot_prepare_forms", False))
        last = _get_setting(db, "autopilot_last_summary", {})
        if isinstance(last, dict):
            state.last_summary = last
        if state.schedule_enabled:
            start_scheduler_thread()


async def run_autopilot_cycle(
    max_analyze: int = 20,
    max_tailor: int = 10,
    max_prepare: int = 5,
    auto_prepare_forms: bool | None = None,
) -> dict:
    """
    Automates everything UP TO (and NEVER past) the human approval gate:
      1. Discover jobs from enabled compliant ATS boards
      2. Analyze unscored discovered jobs with Gemini -> auto-shortlist matches
      3. Generate fact-checked tailored PDF resumes for shortlisted jobs
      4. Optionally pre-fill supported ATS forms (ALWAYS stops before Submit;
         pauses safely on CAPTCHA / login walls)
      5. Sync updated records to Google Sheets (if configured)
    """
    with state._lock:
        if state.running:
            return {"ok": False, "error": "Autopilot is already running."}
        state.running = True
        state.last_error = ""
        state.last_started_at = datetime.now(timezone.utc).isoformat()

    prepare_flag = state.auto_prepare_forms if auto_prepare_forms is None else auto_prepare_forms
    summary = {
        "new_discovered": 0,
        "duplicates_skipped": 0,
        "filtered_out": 0,
        "analyzed": 0,
        "shortlisted": 0,
        "resumes_tailored": 0,
        "grounding_warnings": 0,
        "forms_prepared": 0,
        "needs_manual_action": 0,
        "sheets_synced": 0,
        "errors": [],
    }

    try:
        with SessionLocal() as db:
            # 1. Discover
            run = await run_discovery(db, include_remotive=True, include_email_alerts=False)
            summary["new_discovered"] = run.new_saved
            summary["duplicates_skipped"] = run.duplicates_skipped
            summary["filtered_out"] = run.filtered_out

            mp = db.query(MasterProfile).order_by(desc(MasterProfile.version)).first()
            if not mp or not mp.is_verified_by_user:
                summary["errors"].append("Master Profile not locked yet — skipped AI analysis/tailoring.")
                sync_res = flush_sync_queue(db)
                summary["sheets_synced"] = sync_res.get("synced", 0)
                return _finalize_summary(db, summary)

            profile = MasterProfileData.model_validate(json.loads(mp.profile_json))
            flt = get_runtime_filter_settings(db)
            fast_model = _get_setting(db, "gemini_model_fast", "gemini-3.5-flash-lite")
            tailor_model = _get_setting(db, "gemini_model_tailor", "gemini-3.5-flash-lite")

            # 2. Analyze unscored discovered jobs
            unscored = (
                db.query(Job)
                .filter(Job.status == "discovered", Job.match_score.is_(None))
                .order_by(desc(Job.discovered_at))
                .limit(max_analyze)
                .all()
            )
            for job in unscored:
                try:
                    res = await asyncio.to_thread(
                        analyze_job_against_profile,
                        job.title,
                        job.company,
                        job.location,
                        job.jd_raw,
                        profile,
                        flt["grad_year"],
                        flt["max_yoe"],
                        fast_model,
                    )
                    job.match_score = float(res.match_score)
                    job.role_category = res.role_category or job.role_category
                    job.eligibility_status = res.eligibility_status
                    job.eligibility_notes = res.eligibility_reason
                    job.analysis_json = res.model_dump_json()
                    summary["analyzed"] += 1

                    if res.match_score >= flt["min_shortlist_score"] and res.eligibility_status != "ineligible":
                        job.status = "shortlisted"
                        summary["shortlisted"] += 1
                        db.add(
                            StatusHistory(
                                job_id=job.id,
                                from_status="discovered",
                                to_status="shortlisted",
                                reason=f"Autopilot auto-shortlisted (score {res.match_score})",
                            )
                        )
                    db.commit()
                    enqueue_job_sync(db, job)
                except Exception as exc:
                    db.rollback()
                    summary["errors"].append(f"Analyze {job.company} / {job.title}: {str(exc)[:120]}")

            # 3. Tailor fact-checked resumes for shortlisted jobs without one
            shortlisted = (
                db.query(Job)
                .filter(Job.status == "shortlisted")
                .order_by(desc(Job.match_score))
                .all()
            )
            tailored_count = 0
            for job in shortlisted:
                if tailored_count >= max_tailor:
                    break
                if job.resumes:
                    continue
                try:
                    tailored = await asyncio.to_thread(
                        tailor_resume_with_gemini,
                        profile,
                        job.title,
                        job.company,
                        job.jd_raw,
                        tailor_model,
                    )
                    is_ok, warnings, diff_json = verify_grounding(profile, tailored)
                    html = render_resume_html(profile, tailored)
                    pdf_name = build_pdf_filename(job.company, job.title, job.id)
                    out_path = get_pdf_output_path(pdf_name)
                    await asyncio.to_thread(render_pdf_from_html_sync, html, out_path)

                    rv = ResumeVariant(
                        job_id=job.id,
                        profile_version=mp.version,
                        tailored_json=tailored.model_dump_json(),
                        diff_json=json.dumps(diff_json),
                        grounding_warnings_json=json.dumps(warnings),
                        is_grounded_ok=is_ok,
                        pdf_path=str(out_path),
                        pdf_filename=pdf_name,
                    )
                    db.add(rv)
                    db.commit()
                    enqueue_job_sync(db, job)
                    tailored_count += 1
                    summary["resumes_tailored"] += 1
                    if not is_ok:
                        summary["grounding_warnings"] += 1
                except Exception as exc:
                    db.rollback()
                    summary["errors"].append(f"Tailor {job.company} / {job.title}: {str(exc)[:120]}")

            # 4. Optionally pre-fill supported ATS forms (NEVER clicks Submit!)
            if prepare_flag:
                prepared = 0
                for job in shortlisted:
                    if prepared >= max_prepare:
                        break
                    if get_policy_mode(job.apply_url or job.canonical_url) == "manual_only":
                        continue
                    if any(d.status in ("awaiting_approval", "needs_manual_action", "submitted", "approved") for d in job.drafts):
                        continue
                    if not job.resumes or not job.resumes[0].is_grounded_ok:
                        continue
                    rv = job.resumes[0]
                    draft = ApplicationDraft(
                        job_id=job.id,
                        resume_variant_id=rv.id,
                        status="preparing",
                        form_url=job.apply_url or job.canonical_url,
                        ats_type=job.ats_type,
                    )
                    db.add(draft)
                    db.commit()
                    db.refresh(draft)
                    try:
                        res = await asyncio.to_thread(
                            playwright_worker.prepare_draft,
                            draft.id,
                            draft.form_url,
                            job.ats_type,
                            profile,
                            Path(rv.pdf_path) if rv.pdf_path else None,
                        )
                        draft.status = res["status"]
                        draft.error_message = res.get("error", "")
                        draft.form_fields_json = json.dumps(res.get("fields", []))
                        draft.uncertain_fields_json = json.dumps(res.get("uncertain", []))
                        draft.screenshot_path = res.get("screenshot_path", "")
                        draft.expires_at = res.get("expires_at")
                        db.commit()
                        enqueue_job_sync(db, job)
                        prepared += 1
                        if res["status"] == "awaiting_approval":
                            summary["forms_prepared"] += 1
                        elif res["status"] == "needs_manual_action":
                            summary["needs_manual_action"] += 1
                    except Exception as exc:
                        draft.status = "failed"
                        draft.error_message = str(exc)[:300]
                        db.commit()
                        summary["errors"].append(f"Pre-fill {job.company}: {str(exc)[:120]}")

            # 5. Flush Google Sheets outbox
            sync_res = flush_sync_queue(db)
            summary["sheets_synced"] = sync_res.get("synced", 0)
            return _finalize_summary(db, summary)
    except Exception as exc:
        state.last_error = str(exc)
        summary["errors"].append(str(exc))
        return {"ok": False, "error": str(exc), "summary": summary}
    finally:
        with state._lock:
            state.running = False
            state.last_finished_at = datetime.now(timezone.utc).isoformat()
            if state.schedule_enabled:
                state.next_run_at = (
                    datetime.now(timezone.utc) + timedelta(hours=state.interval_hours)
                ).isoformat()


def _finalize_summary(db: Session, summary: dict) -> dict:
    state.last_summary = summary
    _save_setting(db, "autopilot_last_summary", summary)
    return {"ok": True, "summary": summary}


def _scheduler_loop() -> None:
    while not state._stop_event.is_set():
        now = datetime.now(timezone.utc)
        if state.schedule_enabled and not state.running:
            if not state.next_run_at:
                state.next_run_at = (now + timedelta(hours=state.interval_hours)).isoformat()
            else:
                try:
                    due = datetime.fromisoformat(state.next_run_at)
                except ValueError:
                    due = now + timedelta(hours=state.interval_hours)
                if now >= due:
                    try:
                        asyncio.run(run_autopilot_cycle())
                    except Exception as exc:
                        state.last_error = str(exc)
        time.sleep(30)


def start_scheduler_thread() -> None:
    if state._thread and state._thread.is_alive():
        return
    state._stop_event.clear()
    state._thread = threading.Thread(target=_scheduler_loop, name="autopilot-scheduler", daemon=True)
    state._thread.start()


def update_schedule(db: Session, enabled: bool, interval_hours: int, auto_prepare_forms: bool) -> dict:
    state.schedule_enabled = enabled
    state.interval_hours = max(1, min(168, int(interval_hours)))
    state.auto_prepare_forms = auto_prepare_forms
    _save_setting(db, "autopilot_enabled", state.schedule_enabled)
    _save_setting(db, "autopilot_interval_hours", state.interval_hours)
    _save_setting(db, "autopilot_prepare_forms", state.auto_prepare_forms)
    if enabled:
        state.next_run_at = (datetime.now(timezone.utc) + timedelta(hours=state.interval_hours)).isoformat()
        start_scheduler_thread()
    else:
        state.next_run_at = None
    return get_status()


def get_status() -> dict:
    return {
        "running": state.running,
        "schedule_enabled": state.schedule_enabled,
        "interval_hours": state.interval_hours,
        "auto_prepare_forms": state.auto_prepare_forms,
        "last_started_at": state.last_started_at,
        "last_finished_at": state.last_finished_at,
        "next_run_at": state.next_run_at,
        "last_summary": state.last_summary,
        "last_error": state.last_error,
    }
