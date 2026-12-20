import pytest

from app.db.models import ApplicationDraft, Job
from app.services.browser.submitter import (
    ApprovalRequiredError,
    execute_submit,
    issue_approval_token,
)


class _FakeWorker:
    def __init__(self):
        self.called = False

    def execute_approved_submit(self, draft_id, edited_fields):
        self.called = True
        return {
            "status": "submitted",
            "error": "",
            "confirmation_screenshot_name": "conf.png",
            "confirmation_screenshot_path": "/tmp/conf.png",
        }


def test_submit_blocked_without_explicit_approval(db_session):
    job = Job(canonical_url="https://boards.greenhouse.io/x/jobs/1", title="AI Eng", company="X", status="shortlisted")
    db_session.add(job)
    db_session.flush()
    draft = ApplicationDraft(job_id=job.id, status="awaiting_approval", form_url=job.canonical_url)
    db_session.add(draft)
    db_session.commit()

    worker = _FakeWorker()
    with pytest.raises(ApprovalRequiredError):
        execute_submit(db_session, draft.id, "forged-token", worker=worker)
    assert worker.called is False


def test_submit_succeeds_only_with_valid_single_use_token(db_session):
    job = Job(canonical_url="https://boards.greenhouse.io/y/jobs/2", title="ML Eng", company="Y", status="shortlisted")
    db_session.add(job)
    db_session.flush()
    draft = ApplicationDraft(job_id=job.id, status="awaiting_approval", form_url=job.canonical_url)
    db_session.add(draft)
    db_session.commit()

    token = issue_approval_token(db_session, draft)
    worker = _FakeWorker()

    # Wrong token blocked
    with pytest.raises(ApprovalRequiredError):
        execute_submit(db_session, draft.id, "wrong-token", worker=worker)
    assert worker.called is False

    # Real token succeeds
    res = execute_submit(db_session, draft.id, token, worker=worker)
    assert res["status"] == "submitted"
    assert worker.called is True

    db_session.refresh(job)
    db_session.refresh(draft)
    assert job.status == "applied"
    assert draft.approval_token is None  # single-use token consumed
