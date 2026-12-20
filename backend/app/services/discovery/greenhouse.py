from __future__ import annotations

import httpx

from app.services.discovery.base import DiscoveredJobDTO, strip_html
from app.services.policy import polite_headers


async def fetch_greenhouse(company_name: str, board_slug: str) -> list[DiscoveredJobDTO]:
    url = f"https://boards-api.greenhouse.io/v1/boards/{board_slug}/jobs"
    async with httpx.AsyncClient(timeout=20.0, headers=polite_headers(), follow_redirects=True) as client:
        resp = await client.get(url, params={"content": "true"})
        resp.raise_for_status()
        data = resp.json()

    results: list[DiscoveredJobDTO] = []
    for item in data.get("jobs", []):
        job_url = item.get("absolute_url") or f"https://boards.greenhouse.io/{board_slug}/jobs/{item.get('id')}"
        loc = (item.get("location") or {}).get("name", "")
        depts = [d.get("name", "") for d in item.get("departments", []) if d.get("name")]
        results.append(
            DiscoveredJobDTO(
                title=item.get("title", "").strip(),
                company=company_name,
                url=job_url,
                apply_url=f"{job_url}#app" if "#" not in job_url else job_url,
                location=loc,
                department=", ".join(depts),
                jd_raw=strip_html(item.get("content", "")),
                ats_type="greenhouse",
                ats_job_id=str(item.get("id", "")),
                source_name=f"greenhouse:{board_slug}",
            )
        )
    return results
