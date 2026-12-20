from __future__ import annotations

import httpx

from app.services.discovery.base import DiscoveredJobDTO, strip_html
from app.services.policy import polite_headers


async def fetch_ashby(company_name: str, board_slug: str) -> list[DiscoveredJobDTO]:
    url = f"https://api.ashbyhq.com/posting-api/job-board/{board_slug}"
    async with httpx.AsyncClient(timeout=20.0, headers=polite_headers(), follow_redirects=True) as client:
        resp = await client.get(url)
        resp.raise_for_status()
        data = resp.json()

    results: list[DiscoveredJobDTO] = []
    for item in data.get("jobs", []):
        job_url = item.get("jobUrl") or ""
        apply_url = item.get("applyUrl") or (f"{job_url}/application" if job_url else "")
        loc = item.get("location") or ""
        secondary = [s.get("location", "") for s in (item.get("secondaryLocations") or []) if s.get("location")]
        if secondary:
            loc = ", ".join(dict.fromkeys([loc] + secondary)) if loc else ", ".join(secondary)
        if item.get("isRemote") and "remote" not in loc.lower():
            loc = f"{loc} (Remote)".strip()
        jd = item.get("descriptionPlain") or strip_html(item.get("descriptionHtml", ""))
        results.append(
            DiscoveredJobDTO(
                title=(item.get("title") or "").strip(),
                company=company_name,
                url=job_url,
                apply_url=apply_url,
                location=loc,
                department=item.get("department") or item.get("team") or "",
                jd_raw=jd,
                ats_type="ashby",
                ats_job_id=str(item.get("id", "")),
                source_name=f"ashby:{board_slug}",
            )
        )
    return results
