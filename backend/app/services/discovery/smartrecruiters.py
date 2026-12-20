from __future__ import annotations

import httpx

from app.services.discovery.base import DiscoveredJobDTO, strip_html
from app.services.policy import polite_headers


async def fetch_smartrecruiters(company_name: str, board_slug: str) -> list[DiscoveredJobDTO]:
    base_url = f"https://api.smartrecruiters.com/v1/companies/{board_slug}/postings"
    results: list[DiscoveredJobDTO] = []
    async with httpx.AsyncClient(timeout=20.0, headers=polite_headers(), follow_redirects=True) as client:
        resp = await client.get(base_url, params={"limit": 100, "country": "in"})
        resp.raise_for_status()
        data = resp.json()

        for item in data.get("content", []):
            pid = str(item.get("id", ""))
            loc_obj = item.get("location") or {}
            loc_parts = [loc_obj.get("city", ""), loc_obj.get("region", ""), loc_obj.get("country", "")]
            loc = ", ".join(p for p in loc_parts if p)
            if loc_obj.get("remote") and "remote" not in loc.lower():
                loc = f"{loc} (Remote)".strip()
            job_url = f"https://jobs.smartrecruiters.com/{board_slug}/{pid}"

            # Keep discovery fast: only fetch full JD text if title/location could be relevant
            jd_raw = ""
            if pid and any(
                k in (loc + " " + (item.get("name") or "")).lower()
                for k in ("chennai", "bengaluru", "bangalore", "coimbatore", "india", "remote")
            ):
                try:
                    dresp = await client.get(f"{base_url}/{pid}")
                    if dresp.status_code == 200:
                        djson = dresp.json()
                        sections = (djson.get("jobAd") or {}).get("sections") or {}
                        parts = [
                            strip_html((sections.get(k) or {}).get("text", ""))
                            for k in ("companyDescription", "jobDescription", "qualifications", "additionalInformation")
                        ]
                        jd_raw = "\n\n".join(p for p in parts if p)
                except httpx.HTTPError:
                    pass

            dept = ((item.get("department") or {}).get("label")) or ""
            results.append(
                DiscoveredJobDTO(
                    title=(item.get("name") or "").strip(),
                    company=company_name,
                    url=job_url,
                    apply_url=job_url,
                    location=loc,
                    department=dept,
                    jd_raw=jd_raw,
                    ats_type="smartrecruiters",
                    ats_job_id=pid,
                    source_name=f"smartrecruiters:{board_slug}",
                )
            )
    return results
