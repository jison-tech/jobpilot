from __future__ import annotations

import httpx

from app.services.discovery.base import DiscoveredJobDTO, strip_html
from app.services.policy import polite_headers


async def fetch_remotive_jobs() -> list[DiscoveredJobDTO]:
    """Legal public API for remote software/AI jobs."""
    results: list[DiscoveredJobDTO] = []
    async with httpx.AsyncClient(timeout=20.0, headers=polite_headers(), follow_redirects=True) as client:
        for category in ("software-dev", "data"):
            resp = await client.get(
                "https://remotive.com/api/remote-jobs",
                params={"category": category, "limit": 50},
            )
            if resp.status_code != 200:
                continue
            for item in resp.json().get("jobs", []):
                loc = item.get("candidate_required_location") or "Remote"
                url = item.get("url") or ""
                results.append(
                    DiscoveredJobDTO(
                        title=(item.get("title") or "").strip(),
                        company=(item.get("company_name") or "").strip(),
                        url=url,
                        apply_url=url,
                        location=f"Remote - {loc}" if "remote" not in loc.lower() else loc,
                        department=item.get("category") or category,
                        jd_raw=strip_html(item.get("description", "")),
                        ats_type="remotive",
                        ats_job_id=str(item.get("id", "")),
                        source_name="api:remotive",
                    )
                )
    return results
