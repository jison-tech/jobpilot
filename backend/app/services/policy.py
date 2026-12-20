from __future__ import annotations

from urllib.parse import urlparse

from app.config import settings

# Domains with official public read APIs for job boards
API_SUPPORTED_DOMAINS = {
    "boards.greenhouse.io": "greenhouse",
    "job-boards.greenhouse.io": "greenhouse",
    "boards-api.greenhouse.io": "greenhouse",
    "jobs.lever.co": "lever",
    "api.lever.co": "lever",
    "jobs.ashbyhq.com": "ashby",
    "api.ashbyhq.com": "ashby",
    "jobs.smartrecruiters.com": "smartrecruiters",
    "apply.workable.com": "workable",
}

# Restricted job portals: never scrape or auto-fill; user pastes URL / email alert
MANUAL_ONLY_DOMAINS = (
    "linkedin.com",
    "naukri.com",
    "indeed.com",
    "indeed.co.in",
    "internshala.com",
    "wellfound.com",
    "angel.co",
    "glassdoor.com",
    "glassdoor.co.in",
    "foundit.in",
    "monsterindia.com",
    "instahyre.com",
    "cutshort.io",
)


def extract_domain(url: str) -> str:
    try:
        host = urlparse(url.strip()).hostname or ""
    except ValueError:
        return ""
    host = host.lower()
    if host.startswith("www."):
        host = host[4:]
    return host


def detect_ats_type(url: str) -> str:
    host = extract_domain(url)
    for dom, ats in API_SUPPORTED_DOMAINS.items():
        if host == dom or host.endswith("." + dom):
            return ats
    if "myworkdayjobs.com" in host:
        return "workday"
    if "greenhouse.io" in host:
        return "greenhouse"
    if "lever.co" in host:
        return "lever"
    if "ashbyhq.com" in host:
        return "ashby"
    return "unknown"


def get_policy_mode(url: str) -> str:
    """
    Returns one of:
    - 'api_supported': official public ATS board API & supported form filler
    - 'form_fill_allowed': generic career page (respects robots.txt & CAPTCHA pause)
    - 'manual_only': restricted portal; never scrape or automate form submission
    """
    host = extract_domain(url)
    if not host:
        return "manual_only"

    for restricted in MANUAL_ONLY_DOMAINS:
        if host == restricted or host.endswith("." + restricted):
            return "manual_only"

    if host in API_SUPPORTED_DOMAINS or detect_ats_type(url) in ("greenhouse", "lever", "ashby"):
        return "api_supported"

    return "form_fill_allowed"


def is_automation_allowed(url: str) -> bool:
    return get_policy_mode(url) != "manual_only"


def polite_headers() -> dict[str, str]:
    return {
        "User-Agent": f"{settings.APP_NAME}/1.0 (Local Personal Job Tracker; respectful client)",
        "Accept": "application/json, text/html;q=0.9, */*;q=0.8",
    }
