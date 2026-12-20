from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Protocol

import httpx
from sqlalchemy.orm import Session

from app.config import settings
from app.db.models import Job, SheetSyncQueue


class SheetSyncProvider(Protocol):
    def upsert_records(self, records: list[dict]) -> tuple[bool, str]: ...


class DisabledSync:
    def upsert_records(self, records: list[dict]) -> tuple[bool, str]:
        return False, "Google Sheets sync is disabled (set SHEET_BACKEND=apps_script in .env.local)."


class AppsScriptWebhookSync:
    def __init__(self, webhook_url: str, secret: str):
        self.webhook_url = webhook_url.strip()
        self.secret = secret.strip()

    def upsert_records(self, records: list[dict]) -> tuple[bool, str]:
        if not self.webhook_url or not self.secret:
            return False, "SHEET_WEBHOOK_URL and SHEET_WEBHOOK_SECRET must be set in .env.local."
        try:
            payload = {"secret": self.secret, "records": records}
            if not records:
                payload["action"] = "ping"
            with httpx.Client(timeout=20.0, follow_redirects=True) as client:
                resp = client.post(self.webhook_url, json=payload)
            resp.raise_for_status()
            data = resp.json()
            if not data.get("ok"):
                return False, str(data.get("error", "Webhook rejected request"))
            return True, f"Synced {data.get('upserted', len(records))} row(s)"
        except Exception as exc:
            return False, str(exc)


class ServiceAccountGspreadSync:
    def __init__(self, service_account_json: str, sheet_id: str):
        self.sa_path = service_account_json
        self.sheet_id = sheet_id

    def upsert_records(self, records: list[dict]) -> tuple[bool, str]:
        if not self.sa_path or not self.sheet_id:
            return False, "GOOGLE_SERVICE_ACCOUNT_JSON and GOOGLE_SHEET_ID must be set."
        try:
            import gspread

            gc = gspread.service_account(filename=self.sa_path)
            sh = gc.open_by_key(self.sheet_id)
            try:
                ws = sh.worksheet("Applications")
            except gspread.WorksheetNotFound:
                ws = sh.add_worksheet(title="Applications", rows=500, cols=15)
                ws.append_row([
                    "Job ID", "Company", "Role", "Location", "Work Mode", "Source",
                    "Match Score", "Eligibility", "Status", "Discovered Date",
                    "Applied Date", "Resume File", "Job URL", "Notes", "Last Updated",
                ])

            existing_ids = {str(v): idx + 2 for idx, v in enumerate(ws.col_values(1)[1:])}
            now_iso = datetime.now(timezone.utc).isoformat()
            for rec in records:
                row = [
                    str(rec.get("job_id", "")),
                    rec.get("company", ""),
                    rec.get("title", ""),
                    rec.get("location", ""),
                    rec.get("work_mode", ""),
                    rec.get("source_name", ""),
                    rec.get("match_score") if rec.get("match_score") is not None else "",
                    rec.get("eligibility_status", ""),
                    rec.get("status", ""),
                    rec.get("discovered_at", ""),
                    rec.get("applied_at", ""),
                    rec.get("resume_file", ""),
                    rec.get("canonical_url", ""),
                    rec.get("notes", ""),
                    now_iso,
                ]
                rnum = existing_ids.get(str(rec.get("job_id")))
                if rnum:
                    ws.update(f"A{rnum}:O{rnum}", [row])
                else:
                    ws.append_row(row)
                    existing_ids[str(rec.get("job_id"))] = len(existing_ids) + 2
            return True, f"Synced {len(records)} row(s)"
        except Exception as exc:
            return False, str(exc)


def get_sync_provider() -> SheetSyncProvider:
    backend = (settings.SHEET_BACKEND or "disabled").lower()
    if backend == "apps_script":
        return AppsScriptWebhookSync(settings.SHEET_WEBHOOK_URL, settings.SHEET_WEBHOOK_SECRET)
    if backend == "gspread":
        return ServiceAccountGspreadSync(settings.GOOGLE_SERVICE_ACCOUNT_JSON, settings.GOOGLE_SHEET_ID)
    return DisabledSync()


def serialize_job_for_sheet(job: Job) -> dict:
    latest_resume = job.resumes[0].pdf_filename if job.resumes else ""
    latest_draft_status = job.drafts[0].status if job.drafts else ""
    analysis = {}
    if job.analysis_json:
        try:
            analysis = json.loads(job.analysis_json)
        except json.JSONDecodeError:
            analysis = {}
    matched_skills = ", ".join(analysis.get("matched_skills") or [])
    missing_skills = ", ".join(analysis.get("missing_skills") or [])
    prep_summary = (analysis.get("summary") or job.eligibility_notes or "")[:500]
    return {
        "job_id": job.id,
        "company": job.company,
        "title": job.title,
        "location": job.location,
        "work_mode": job.work_mode,
        "source_name": job.source_name,
        "match_score": job.match_score,
        "eligibility_status": job.eligibility_status,
        "status": job.status,
        "draft_status": latest_draft_status,
        "matched_skills": matched_skills,
        "missing_skills": missing_skills,
        "prep_summary": prep_summary,
        "discovered_at": job.discovered_at.isoformat() if job.discovered_at else "",
        "applied_at": job.applied_at.isoformat() if job.applied_at else "",
        "resume_file": latest_resume,
        "canonical_url": job.canonical_url,
        "notes": job.notes,
    }


def enqueue_job_sync(db: Session, job: Job) -> SheetSyncQueue:
    item = SheetSyncQueue(
        job_id=job.id,
        payload_json=json.dumps(serialize_job_for_sheet(job)),
        status="pending",
    )
    db.add(item)
    db.commit()
    return item


def flush_sync_queue(db: Session, provider: SheetSyncProvider | None = None) -> dict:
    prov = provider or get_sync_provider()
    pending = (
        db.query(SheetSyncQueue)
        .filter(SheetSyncQueue.status.in_(["pending", "failed"]))
        .order_by(SheetSyncQueue.id.asc())
        .limit(100)
        .all()
    )
    if not pending:
        return {"ok": True, "synced": 0, "failed": 0, "message": "Queue empty"}

    # Deduplicate by job_id keeping latest payload
    latest_by_job: dict[int, dict] = {}
    for item in pending:
        latest_by_job[item.job_id] = json.loads(item.payload_json)

    ok, msg = prov.upsert_records(list(latest_by_job.values()))
    now = datetime.now(timezone.utc)
    for item in pending:
        item.attempts += 1
        if ok:
            item.status = "synced"
            item.synced_at = now
            item.last_error = ""
        else:
            item.status = "failed"
            item.last_error = msg[:500]
    db.commit()
    return {
        "ok": ok,
        "synced": len(latest_by_job) if ok else 0,
        "failed": 0 if ok else len(latest_by_job),
        "message": msg,
    }
