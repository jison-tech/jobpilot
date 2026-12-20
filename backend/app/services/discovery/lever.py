from __future__ import annotations

import httpx

from app.services.discovery.base import DiscoveredJobDTO, strip_html
from app.services.policy import polite_headers


async def fetch_lever(company_name: str, board_slug: str) -> list[DiscoveredJobDTO]:
    url = f"https://api.lever.co/v0/postings/{board_slug}"
    async with httpx.AsyncClient(timeout=20.0, headers=polite_headers(), follow_redirects=True) as client:
        resp = await client.get(url, params={"mode": "json"})
        resp.raise_for_status()
        items = resp.json()

    if not isinstance(items, list):
        return []

    results: list[DiscoveredJobDTO] = []
    for item in items:
        cats = item.get("categories") or {}
        loc = cats.get("location") or ""
        if cats.get("allLocations"):
            all_locs = [loc_item for loc_item in cats["allLocations"] if loc_item]
            if all_locs:
                loc = ", ".join(dict.fromkeys(all_locs))
        desc_parts = [strip_html(item.get("description", ""))]
        for lst in item.get("lists") or []:
            header = lst.get("text", "")
            content = strip_html(lst.get("content", ""))
            if header or content:
                desc_parts.append(f"{header}\n{content}".strip())
        additional = strip_html(item.get("additional", ""))
        if additional:
            desc_parts.append(additional)

        hosted_url = item.get("hostedUrl") or ""
        apply_url = item.get("applyUrl") or (f"{hosted_url}/apply" if hosted_url else "")
        results.append(
            DiscoveredJobDTO(
                title=(item.get("text") or "").strip(),
                company=company_name,
                url=hosted_url,
                apply_url=apply_url,
                location=loc,
                department=cats.get("department") or cats.get("team") or "",
                jd_raw="\n\n".join(p for p in desc_parts if p),
                ats_type="lever",
                ats_job_id=str(item.get("id", "")),
                source_name=f"lever:{board_slug}",
            )
        )
    return results
