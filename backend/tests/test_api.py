from fastapi.testclient import TestClient

from app.main import app


def test_health_and_stats():
    with TestClient(app) as client:
        r = client.get("/api/health")
        assert r.status_code == 200
        assert r.json()["ok"] is True

        s = client.get("/api/jobs/stats")
        assert s.status_code == 200
        data = s.json()
        for key in ("discovered", "shortlisted", "applied", "rejected", "interview", "awaiting_approval"):
            assert key in data

        src = client.get("/api/sources")
        assert src.status_code == 200
        assert len(src.json()["items"]) >= 1


def test_restricted_portal_import_is_excluded():
    with TestClient(app) as client:
        for url in (
            "https://www.linkedin.com/jobs/view/9999999999",
            "https://wellfound.com/jobs/123456",
            "https://www.naukri.com/job-listings-ai-chennai",
        ):
            r = client.post(
                "/api/jobs/import-url",
                json={
                    "url": url,
                    "title": "AI Engineer Fresher Test",
                    "company": "TestCorp",
                    "location": "Chennai, India",
                    "jd_text": "Python and ML skills for 2027 graduate.",
                },
            )
            assert r.status_code == 400
            assert "excluded" in r.json()["detail"].lower()
