from __future__ import annotations

import hmac
import json
import secrets
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.db.models import ApplicationDraft, Job, StatusHistory
from app.schemas.application import FormFieldEntry
from app.services.browser.session_manager import playwright_worker
from app.services.sheets_sync import enqueue_job_sync


class ApprovalRequiredError(PermissionError):
    """Raised whenever code attempts to submit without an explicit user approval token."""


def issue_approval_token(db: Session, draft: ApplicationDraft) -> str:
    if draft.status not in ("awaiting_approval", "needs_manual_action"):
        raise ApprovalRequiredError(f"Draft in status '{draft.status}' cannot be approved for submission.")
    token = secrets.token_urlsafe(32)
    draft.approval_token = token
    draft.approved_at = datetime.now(timezone.utc)
    draft.status = "approved"
    db.commit()
    db.refresh(draft)
    return token


def execute_submit(
    db: Session,
    draft_id: int,
    approval_token: str,
    worker=None,
) -> dict:
    """
    HARD APPROVAL GATE:
    Refuses to run browser submit unless:
      1. Draft exists and status == 'approved'
      2. Draft has a persisted non-empty approval_token
      3. Provided approval_token matches using constant-time compare
    """
    draft = db.query(ApplicationDraft).filter(ApplicationDraft.id == draft_id).first()
    if not draft:
        raise ValueError(f"Application draft {draft_id} not found.")
    if draft.status != "approved":
        raise ApprovalRequiredError("Draft must be explicitly approved in the dashboard before submission.")
    if not draft.approval_token or not approval_token:
        raise ApprovalRequiredError("Missing explicit approval token.")
    if not hmac.compare_digest(draft.approval_token, approval_token):
        raise ApprovalRequiredError("Invalid approval token.")

    draft.status = "submitting"
    db.commit()

    raw_fields = json.loads(draft.form_fields_json or "[]")
    edited_fields = [FormFieldEntry.model_validate(f) for f in raw_fields]

    pw = worker or playwright_worker
    result = pw.execute_approved_submit(draft.id, edited_fields)

    # Consume token (single-use)
    draft.approval_token = None
    if result.get("confirmation_screenshot_path"):
        draft.confirmation_screenshot_path = result["confirmation_screenshot_path"]

    job = db.query(Job).filter(Job.id == draft.job_id).first()
    if result["status"] == "submitted":
        draft.status = "submitted"
        draft.submitted_at = datetime.now(timezone.utc)
        draft.error_message = ""
        if job:
            old_status = job.status
            job.status = "applied"
            job.applied_at = draft.submitted_at
            db.add(
                StatusHistory(
                    job_id=job.id,
                    from_status=old_status,
                    to_status="applied",
                    reason=f"Submitted after dashboard approval (draft #{draft.id})",
                )
            )
            db.commit()
            enqueue_job_sync(db, job)
    else:
        draft.status = result.get("status", "needs_manual_action")
        draft.error_message = result.get("error", "")
        db.commit()

    db.refresh(draft)
    return {
        "draft_id": draft.id,
        "status": draft.status,
        "error": draft.error_message,
        "confirmation_screenshot_name": result.get("confirmation_screenshot_name", ""),
    }
