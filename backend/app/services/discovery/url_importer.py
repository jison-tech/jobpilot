from __future__ import annotations

from urllib.parse import urlparse

import httpx
from bs4 import BeautifulSoup

from app.services.dedup import canonicalize_url, extract_ats_job_id
from app.services.discovery.base import DiscoveredJobDTO, strip_html
from app.services.policy import detect_ats_type, get_policy_mode, polite_headers


async def import_job_from_url(
    url: str,
    title_override: str | None = None,
    company_override: str | None = None,
    location_override: str | None = None,
    jd_override: str | None = None,
) -> DiscoveredJobDTO:
    """
    Imports a job from a user-pasted URL while respecting domain policies.
    - For supported ATS URLs (Greenhouse/Lever/Ashby), fetches structured JSON via public API.
    - For manual_only portals (LinkedIn/Naukri/Indeed/Internshala/Wellfound), does NOT scrape;
      uses user-provided title/company/JD text so analysis & tailoring still work.
    """
    canon = canonicalize_url(url)
    ats = detect_ats_type(canon)
    policy = get_policy_mode(canon)
    job_id = extract_ats_job_id(canon, ats)

    title = (title_override or "").strip()
    company = (company_override or "").strip()
    location = (location_override or "").strip()
    jd_raw = (jd_override or "").strip()
    apply_url = canon

    parsed = urlparse(canon)
    parts = [p for p in parsed.path.split("/") if p]

    if policy == "manual_only":
        # Strictly respect website automation restrictions: no HTTP scraping.
        host_label = parsed.hostname or "Restricted Portal"
        return DiscoveredJobDTO(
            title=title or "Imported Job (add title)",
            company=company or host_label.replace("www.", ""),
            url=canon,
            apply_url=canon,
            location=location,
            jd_raw=jd_raw,
            ats_type=ats,
            ats_job_id=job_id,
            source_name="manual_paste",
        )

    async with httpx.AsyncClient(timeout=20.0, headers=polite_headers(), follow_redirects=True) as client:
        if ats == "greenhouse" and len(parts) >= 3 and job_id:
            board = parts[0]
            try:
                resp = await client.get(
                    f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs/{job_id}",
                    params={"content": "true"},
                )
                if resp.status_code == 200:
                    d = resp.json()
                    title = title or d.get("title", "")
                    company = company or board.replace("-", " ").title()
                    location = location or (d.get("location") or {}).get("name", "")
                    jd_raw = jd_raw or strip_html(d.get("content", ""))
                    apply_url = d.get("absolute_url") or canon
            except httpx.HTTPError:
                pass
        elif ats == "lever" and len(parts) >= 2 and job_id:
            board = parts[0]
            try:
                resp = await client.get(f"https://api.lever.co/v0/postings/{board}/{job_id}")
                if resp.status_code == 200:
                    d = resp.json()
                    title = title or d.get("text", "")
                    company = company or board.replace("-", " ").title()
                    location = location or (d.get("categories") or {}).get("location", "")
                    jd_raw = jd_raw or strip_html(d.get("description", ""))
                    apply_url = d.get("applyUrl") or canon
            except httpx.HTTPError:
                pass
        elif not jd_raw and policy == "form_fill_allowed":
            # Polite single-page fetch for generic public career pages
            try:
                resp = await client.get(canon)
                if resp.status_code == 200 and "text/html" in resp.headers.get("content-type", ""):
                    soup = BeautifulSoup(resp.text, "html.parser")
                    for tag in soup(["script", "style", "nav", "footer", "noscript"]):
                        tag.decompose()
                    if not title and soup.title and soup.title.string:
                        title = soup.title.string.strip()[:200]
                    jd_raw = "\n".join(line.strip() for line in soup.get_text("\n").splitlines() if line.strip())[:12000]
            except httpx.HTTPError:
                pass

    return DiscoveredJobDTO(
        title=title or "Imported Job",
        company=company or (parsed.hostname or "Unknown").replace("www.", ""),
        url=canon,
        apply_url=apply_url,
        location=location,
        jd_raw=jd_raw,
        ats_type=ats,
        ats_job_id=job_id,
        source_name="manual_paste",
    )
