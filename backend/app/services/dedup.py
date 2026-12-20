from __future__ import annotations

import hashlib
import re
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from rapidfuzz import fuzz
from sqlalchemy.orm import Session

from app.db.models import Job
from app.services.policy import detect_ats_type

TRACKING_PARAMS = {
    "utm_source",
    "utm_medium",
    "utm_campaign",
    "utm_term",
    "utm_content",
    "ref",
    "source",
    "src",
    "gh_src",
    "lever-source",
    "lever-origin",
    "trk",
    "fbclid",
    "gclid",
}

COMPANY_NOISE_RE = re.compile(
    r"\b(pvt\.?|private|ltd\.?|limited|inc\.?|incorporated|corp\.?|corporation|llc|llp|technologies|tech|software|india|solutions)\b",
    re.IGNORECASE,
)

TITLE_ALIAS_RE = [
    (re.compile(r"\bjr\.?\b", re.IGNORECASE), "junior"),
    (re.compile(r"\bsr\.?\b", re.IGNORECASE), "senior"),
    (re.compile(r"\bml\b", re.IGNORECASE), "machine learning"),
    (re.compile(r"\bswe\b", re.IGNORECASE), "software engineer"),
    (re.compile(r"\bsde\b", re.IGNORECASE), "software engineer"),
    (re.compile(r"\bfront[\s\-]?end\b", re.IGNORECASE), "frontend"),
    (re.compile(r"\bback[\s\-]?end\b", re.IGNORECASE), "backend"),
    (re.compile(r"\bfull[\s\-]?stack\b", re.IGNORECASE), "fullstack"),
]

CITY_ALIASES = {
    "bangalore": "bengaluru",
    "blr": "bengaluru",
    "madras": "chennai",
    "chn": "chennai",
    "cbe": "coimbatore",
    "wfh": "remote",
    "work from home": "remote",
}


def canonicalize_url(url: str) -> str:
    raw = (url or "").strip()
    if not raw:
        return ""
    parsed = urlparse(raw)
    scheme = (parsed.scheme or "https").lower()
    netloc = parsed.netloc.lower()
    if netloc.startswith("www."):
        netloc = netloc[4:]
    path = re.sub(r"/+", "/", parsed.path).rstrip("/")
    query_items = [
        (k, v)
        for k, v in parse_qsl(parsed.query, keep_blank_values=False)
        if k.lower() not in TRACKING_PARAMS and not k.lower().startswith("utm_")
    ]
    query_items.sort()
    query = urlencode(query_items)
    return urlunparse((scheme, netloc, path, "", query, ""))


def extract_ats_job_id(url: str, ats_type: str | None = None) -> str:
    canon = canonicalize_url(url)
    ats = ats_type or detect_ats_type(canon)
    parsed = urlparse(canon)
    parts = [p for p in parsed.path.split("/") if p]

    if ats == "greenhouse":
        if "jobs" in parts:
            idx = parts.index("jobs")
            if idx + 1 < len(parts):
                return parts[idx + 1]
    elif ats == "lever" and len(parts) >= 2:
        if parts[-1] == "apply" and len(parts) >= 3:
            return parts[-2]
        return parts[-1]
    elif ats == "ashby" and len(parts) >= 2:
        if parts[-1] == "application" and len(parts) >= 3:
            return parts[-2]
        return parts[-1]
    elif ats == "smartrecruiters" and len(parts) >= 2:
        return parts[-1].split("-")[0]
    return ""


def normalize_company(name: str) -> str:
    text = COMPANY_NOISE_RE.sub(" ", name or "")
    text = re.sub(r"[^a-z0-9]+", " ", text.lower())
    return " ".join(text.split())


def normalize_title(title: str) -> str:
    text = title or ""
    for pat, repl in TITLE_ALIAS_RE:
        text = pat.sub(repl, text)
    text = re.sub(r"[^a-z0-9]+", " ", text.lower())
    return " ".join(text.split())


def normalize_location(location: str) -> str:
    text = (location or "").lower()
    for alias, canon in CITY_ALIASES.items():
        text = re.sub(rf"\b{re.escape(alias)}\b", canon, text)
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return " ".join(text.split())


def compute_fingerprint(company: str, title: str, location: str) -> str:
    key = f"{normalize_company(company)}|{normalize_title(title)}|{normalize_location(location)}"
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


def compute_jd_hash(jd_text: str) -> str:
    cleaned = " ".join((jd_text or "").lower().split())
    return hashlib.sha256(cleaned.encode("utf-8")).hexdigest()


def find_duplicate(
    db: Session,
    canonical_url: str,
    company: str,
    title: str,
    location: str,
    ats_type: str = "",
    ats_job_id: str = "",
    fuzzy_threshold: int = 92,
) -> Job | None:
    """Checks across ALL statuses (including applied/rejected) to avoid duplicates."""
    if canonical_url:
        hit = db.query(Job).filter(Job.canonical_url == canonical_url).first()
        if hit:
            return hit

    if ats_type and ats_job_id:
        hit = (
            db.query(Job)
            .filter(Job.ats_type == ats_type, Job.ats_job_id == ats_job_id)
            .first()
        )
        if hit:
            return hit

    fp = compute_fingerprint(company, title, location)
    hit = db.query(Job).filter(Job.fingerprint_hash == fp).first()
    if hit:
        return hit

    norm_comp = normalize_company(company)
    norm_title = normalize_title(title)
    norm_loc = normalize_location(location)

    # Check candidate jobs from the same company (cheap in SQLite)
    candidates = db.query(Job).all()
    for cand in candidates:
        if normalize_company(cand.company) != norm_comp:
            continue
        title_score = fuzz.token_set_ratio(norm_title, normalize_title(cand.title))
        if title_score >= fuzzy_threshold:
            cand_loc = normalize_location(cand.location)
            if not norm_loc or not cand_loc:
                return cand
            if fuzz.token_set_ratio(norm_loc, cand_loc) >= 80:
                return cand
    return None
