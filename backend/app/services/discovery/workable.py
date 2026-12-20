from __future__ import annotations

import httpx

from app.services.discovery.base import DiscoveredJobDTO, strip_html
from app.services.policy import polite_headers


async def fetch_workable(company_name: str, board_slug: str) -> list[DiscoveredJobDTO]:
    url = f"https://apply.workable.com/api/v1/widget/accounts/{board_slug}"
    async with httpx.AsyncClient(timeout=20.0, headers=polite_headers(), follow_redirects=True) as client:
        resp = await client.get(url, params={"details": "true"})
        resp.raise_for_status()
        data = resp.json()

    results: list[DiscoveredJobDTO] = []
    for item in data.get("jobs", []):
        locs = [item.get("city", ""), item.get("state", ""), item.get("country", "")]
        loc = ", ".join(p for p in locs if p)
        if item.get("telecommuting") and "remote" not in loc.lower():
            loc = f"{loc} (Remote)".strip()
        job_url = item.get("url") or f"https://apply.workable.com/{board_slug}/j/{item.get('shortcode', '')}/"
        results.append(
            DiscoveredJobDTO(
                title=(item.get("title") or "").strip(),
                company=company_name,
                url=job_url,
                apply_url=item.get("application_url") or job_url,
                location=loc,
                department=item.get("department") or "",
                jd_raw=strip_html(item.get("description", "")),
                ats_type="workable",
                ats_job_id=str(item.get("shortcode", "")),
                source_name=f"workable:{board_slug}",
            )
        )
    return results
