from __future__ import annotations

import re
from dataclasses import dataclass

from app.services.dedup import normalize_location

TARGET_ROLE_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("AI Engineer", re.compile(r"\b(ai|genai|gen\s*ai|llm|agentic|nlp|computer\s*vision|applied\s*ai)\b.*\b(engineer|developer|intern|trainee|scientist|associate)\b|\b(ai|llm|genai)\s*(engineer|dev|developer)\b", re.IGNORECASE)),
    ("ML Engineer", re.compile(r"\b(machine\s*learning|ml|deep\s*learning|mlops|data\s*scientist)\b", re.IGNORECASE)),
    ("Python Developer", re.compile(r"\b(python|django|fastapi|flask)\b", re.IGNORECASE)),
    ("Frontend Developer", re.compile(r"\b(front[\s\-]?end|react(\.?js)?|next\.?js|ui\s*engineer|web\s*developer|javascript|typescript|vue|angular)\b", re.IGNORECASE)),
    ("Software Engineer", re.compile(r"\b(software\s*(engineer|developer)|sde[\s\-]?1?|swe|graduate\s*engineer|associate\s*engineer|trainee\s*engineer|full[\s\-]?stack|backend\s*engineer)\b", re.IGNORECASE)),
]

SENIOR_REJECT_RE = re.compile(
    r"\b(senior|sr\.?|staff|principal|lead|manager|director|vp|head\s+of|architect|distinguished|sde[\s\-]?[2345]|iii|ii\b|level\s*[345])\b",
    re.IGNORECASE,
)

UNRELATED_REJECT_RE = re.compile(
    r"\b(sales|account\s*executive|marketing|recruiter|hr\b|human\s*resource|finance|accounting|legal|customer\s*support|content\s*writer|graphic\s*designer|business\s*development|bde\b|supply\s*chain|operations\s*manager)\b",
    re.IGNORECASE,
)

FRESHER_SIGNAL_RE = re.compile(
    r"\b(fresher|freshers|new\s*grad|graduate|campus|entry[\s\-]?level|trainee|intern(ship)?|0\s*[\-–to]+\s*[12]\s*(yrs?|years?)|2027|2026/2027|early\s*career|junior|associate)\b",
    re.IGNORECASE,
)

MIN_YOE_RE = re.compile(
    r"(?:minimum|at\s*least|min\.?|requires?)?\s*(\d{1,2})\s*\+?\s*(?:to\s*\d{1,2}\s*)?(?:years?|yrs?)\s*(?:of)?\s*(?:experience|exp)",
    re.IGNORECASE,
)

# India state / remote signals for city matching
REMOTE_INDIA_RE = re.compile(
    r"\b(remote|work\s*from\s*home|wfh|distributed|anywhere\s*in\s*india|india\s*remote)\b",
    re.IGNORECASE,
)


@dataclass
class FilterResult:
    passed: bool
    role_category: str
    work_mode: str
    eligibility_status: str  # eligible | borderline | ineligible
    reason: str


def detect_work_mode(location: str, jd_text: str = "") -> str:
    combined = f"{location} {jd_text[:600]}".lower()
    if "hybrid" in combined:
        return "hybrid"
    if REMOTE_INDIA_RE.search(location or ""):
        return "remote"
    if "on-site" in combined or "onsite" in combined or "in-office" in combined:
        return "onsite"
    return "unknown"


def detect_role_category(title: str) -> str:
    for category, pattern in TARGET_ROLE_PATTERNS:
        if pattern.search(title or ""):
            return category
    return ""


def evaluate_hard_filters(
    title: str,
    location: str,
    jd_text: str,
    target_cities: list[str],
    allow_remote_india: bool = True,
    max_yoe: int = 1,
    grad_year: int = 2027,
) -> FilterResult:
    t = title or ""
    loc_norm = normalize_location(location or "")
    work_mode = detect_work_mode(location, jd_text)

    if UNRELATED_REJECT_RE.search(t):
        return FilterResult(False, "", work_mode, "ineligible", f"Unrelated role: {t}")

    if SENIOR_REJECT_RE.search(t):
        return FilterResult(False, "", work_mode, "ineligible", f"Seniority excluded: {t}")

    role_cat = detect_role_category(t)
    if not role_cat:
        # Also allow generic titles if JD heavily mentions AI/ML/Python/Frontend? No—stay focused on title first.
        return FilterResult(False, "", work_mode, "ineligible", "Title does not match target roles")

    # Location check
    city_norms = {normalize_location(c) for c in target_cities if c.strip()}
    # Ensure aliases
    if "bengaluru" in city_norms:
        city_norms.add("bangalore")
    if "chennai" in city_norms:
        city_norms.add("madras")

    city_matched = any(c in loc_norm for c in city_norms)
    india_mentioned = "india" in loc_norm or "tamil nadu" in loc_norm or "karnataka" in loc_norm
    is_remote_location = bool(REMOTE_INDIA_RE.search(location or ""))
    # Only accept remote if it's India/global-remote (reject US/UK/Canada/EU country-locked remote)
    NON_INDIA_REGION_RE = re.compile(
        r"\b(us\s*remote|remote\s*us|usa|united\s*states|canada|toronto|vancouver|uk\b|united\s*kingdom|"
        r"london|eu\b|europe|emea|germany|berlin|france|paris|poland|ireland|netherlands|spain|"
        r"portugal|israel|australia|brazil|mexico|latam|japan|singapore|korea|chicago|seattle|"
        r"san\s*francisco|new\s*york|boston|austin|california|san\s*mateo|north\s*america)\b",
        re.IGNORECASE,
    )
    has_non_india_region = bool(NON_INDIA_REGION_RE.search(loc_norm))
    remote_ok = allow_remote_india and is_remote_location and (india_mentioned or not has_non_india_region)

    if loc_norm and not city_matched and not remote_ok:
        return FilterResult(
            False,
            role_cat,
            work_mode,
            "ineligible",
            f"Location outside target cities ({location})",
        )

    # Experience & graduation check
    text = f"{t}\n{jd_text or ''}"
    has_fresher_signal = bool(FRESHER_SIGNAL_RE.search(text))

    yoe_matches = [int(m.group(1)) for m in MIN_YOE_RE.finditer(text)]
    # Ignore absurd matches like "10 years ago" (> 15) and require check
    relevant_yoe = [y for y in yoe_matches if 0 < y <= 15]
    if relevant_yoe:
        min_req = min(relevant_yoe)
        if min_req >= max(3, max_yoe + 2) and not has_fresher_signal:
            return FilterResult(
                False,
                role_cat,
                work_mode,
                "ineligible",
                f"Requires ~{min_req}+ years experience",
            )
        if min_req > max_yoe and not has_fresher_signal:
            return FilterResult(
                True,
                role_cat,
                work_mode,
                "borderline",
                f"Mentions {min_req}+ yrs experience; verify eligibility",
            )

    # Explicitly restricted past grad year without 2027/fresher wording
    grad_str = str(grad_year)
    if re.search(r"\b(only\s*202[0-5]|batch\s*of\s*202[0-5])\b", text, re.IGNORECASE) and grad_str not in text:
        return FilterResult(
            False,
            role_cat,
            work_mode,
            "ineligible",
            f"Appears restricted to earlier batch (not {grad_year})",
        )

    if has_fresher_signal:
        return FilterResult(True, role_cat, work_mode, "eligible", "Fresher/graduate signal detected")
    if not loc_norm:
        return FilterResult(True, role_cat, work_mode, "borderline", "Location unspecified; verify eligibility")
    return FilterResult(True, role_cat, work_mode, "borderline", "Matched role & location; verify YOE in JD")
