from app.db.models import Job
from app.services.dedup import (
    canonicalize_url,
    compute_fingerprint,
    extract_ats_job_id,
    find_duplicate,
    normalize_location,
)


def test_canonicalize_strips_tracking_params():
    u1 = "https://www.boards.greenhouse.io/acme/jobs/12345/?utm_source=linkedin&gh_src=abc"
    u2 = "https://boards.greenhouse.io/acme/jobs/12345"
    assert canonicalize_url(u1) == canonicalize_url(u2)
    assert extract_ats_job_id(u1) == "12345"


def test_city_alias_normalization():
    assert normalize_location("Bangalore, India") == "bengaluru india"
    assert normalize_location("Madras") == "chennai"
    assert normalize_location("CBE, Tamil Nadu") == "coimbatore tamil nadu"


def test_fuzzy_dedup_catches_cross_portal_duplicate_even_after_applied(db_session):
    existing = Job(
        canonical_url="https://boards.greenhouse.io/acme/jobs/101",
        ats_type="greenhouse",
        ats_job_id="101",
        title="Jr. ML Engineer",
        company="Acme Technologies Pvt Ltd",
        location="Bangalore, India",
        fingerprint_hash=compute_fingerprint("Acme Technologies Pvt Ltd", "Jr. ML Engineer", "Bangalore, India"),
        status="applied",
    )
    db_session.add(existing)
    db_session.commit()

    dup = find_duplicate(
        db_session,
        canonical_url="https://acme.com/careers/junior-ml-engineer",
        company="Acme Inc.",
        title="Junior Machine Learning Engineer",
        location="Bengaluru, India",
    )
    assert dup is not None
    assert dup.id == existing.id
    assert dup.status == "applied"
