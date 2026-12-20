from app.db.models import Job, SheetSyncQueue
from app.services.sheets_sync import enqueue_job_sync, flush_sync_queue


class _FakeProvider:
    def __init__(self, should_succeed: bool):
        self.should_succeed = should_succeed
        self.batches = []

    def upsert_records(self, records):
        self.batches.append(records)
        if self.should_succeed:
            return True, f"Synced {len(records)}"
        return False, "Network timeout"


def test_sync_outbox_retries_after_failure(db_session):
    job = Job(canonical_url="https://boards.greenhouse.io/z/jobs/3", title="Python Dev", company="Z", status="shortlisted")
    db_session.add(job)
    db_session.commit()

    enqueue_job_sync(db_session, job)
    r1 = flush_sync_queue(db_session, provider=_FakeProvider(should_succeed=False))
    assert r1["ok"] is False
    assert r1["failed"] == 1
    assert db_session.query(SheetSyncQueue).first().status == "failed"

    r2 = flush_sync_queue(db_session, provider=_FakeProvider(should_succeed=True))
    assert r2["ok"] is True
    assert r2["synced"] == 1
    assert db_session.query(SheetSyncQueue).first().status == "synced"
