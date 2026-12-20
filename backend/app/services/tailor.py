from __future__ import annotations

import re
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape
from pydantic import BaseModel, Field

from app.config import RESUMES_DIR
from app.schemas.profile import MasterProfileData
from app.schemas.resume import TailoredBulletGroup, TailoredResumeOutput
from app.services.gemini_client import GeminiService


class _TailoredSkillsBuckets(BaseModel):
    languages: list[str] = Field(default_factory=list)
    ai_ml: list[str] = Field(default_factory=list)
    backend: list[str] = Field(default_factory=list)
    frontend: list[str] = Field(default_factory=list)
    tools_cloud: list[str] = Field(default_factory=list)


class _GeminiTailoredResumeSchema(BaseModel):
    """Gemini-compatible schema (no dict/additionalProperties fields)."""

    headline: str = ""
    summary: str = ""
    selected_skills: _TailoredSkillsBuckets = Field(default_factory=_TailoredSkillsBuckets)
    selected_experience: list[TailoredBulletGroup] = Field(default_factory=list)
    selected_projects: list[TailoredBulletGroup] = Field(default_factory=list)
    selected_certifications: list[str] = Field(default_factory=list)
    selected_achievements: list[str] = Field(default_factory=list)
    tailoring_rationale: str = ""

TEMPLATES_DIR = Path(__file__).resolve().parents[1] / "templates"
_jinja = Environment(
    loader=FileSystemLoader(str(TEMPLATES_DIR)),
    autoescape=select_autoescape(["html", "xml"]),
)

NUMBER_RE = re.compile(r"\b\d+(?:\.\d+)?%?\+?\b")
STOPWORDS = {
    "a", "an", "the", "and", "or", "for", "with", "using", "via", "to", "in", "on", "of",
    "by", "as", "is", "are", "was", "were", "at", "from", "into", "over", "under", "that",
    "this", "built", "developed", "designed", "implemented", "created", "improved", "led",
    "reduced", "increased", "optimized", "automated", "engineered", "integrated", "deployed",
    "maintained", "collaborated", "achieved", "delivered", "across", "end", "real", "time",
    "data", "model", "models", "app", "application", "system", "systems", "web", "api", "apis",
    "pipeline", "pipelines", "user", "users", "team", "project", "feature", "features",
    "code", "testing", "test", "tests", "performance", "accuracy", "latency", "scale", "scalable",
}

SKILL_ALIASES = {
    "js": "javascript",
    "ts": "typescript",
    "py": "python",
    "ml": "machine learning",
    "dl": "deep learning",
    "genai": "generative ai",
    "llm": "llms",
    "react.js": "react",
    "reactjs": "react",
    "next.js": "nextjs",
    "node.js": "nodejs",
    "postgres": "postgresql",
    "k8s": "kubernetes",
    "tf": "tensorflow",
    "hf": "hugging face",
}


def _norm_token(tok: str) -> str:
    t = tok.strip().lower().rstrip(".,;:()[]{}")
    return SKILL_ALIASES.get(t, t)


def _flatten_profile_skills(profile: MasterProfileData) -> set[str]:
    allowed: set[str] = set()
    for items in profile.skills.values():
        for s in items:
            allowed.add(_norm_token(s))
            for part in re.split(r"[/,()]+", s):
                if part.strip():
                    allowed.add(_norm_token(part))
    for p in profile.projects:
        for s in p.tech_stack:
            allowed.add(_norm_token(s))
    return {x for x in allowed if x}


def _extract_numbers(text: str) -> set[str]:
    return {m.group(0).lower().rstrip("+") for m in NUMBER_RE.finditer(text or "")}


def verify_grounding(
    profile: MasterProfileData,
    tailored: TailoredResumeOutput,
) -> tuple[bool, list[dict], dict]:
    """
    Deterministic non-fabrication verifier.
    Checks:
      1. Every referenced experience/project source_id exists in MasterProfile.
      2. Every selected skill exists in MasterProfile verified skills/tech stacks.
      3. Every numeric metric in a tailored bullet exists in the corresponding original entry.
      4. Every selected certification / achievement exists in MasterProfile.
    Returns (is_grounded_ok, warnings, diff_json).
    """
    warnings: list[dict] = []
    allowed_skills = _flatten_profile_skills(profile)
    # Also allow text from the whole profile for looser numeric context checks
    exp_map = {e.id: e for e in profile.experience}
    proj_map = {p.id: p for p in profile.projects}

    # 1. Verify skills
    for cat, items in tailored.selected_skills.items():
        for s in items:
            norm = _norm_token(s)
            if norm not in allowed_skills and s.lower() not in " ".join(allowed_skills):
                warnings.append(
                    {
                        "type": "unverified_skill",
                        "section": f"skills.{cat}",
                        "value": s,
                        "message": f"Skill '{s}' is not present in your verified Master Profile.",
                    }
                )

    # 2. Verify experience entries & metrics
    exp_diffs = []
    for grp in tailored.selected_experience:
        src = exp_map.get(grp.source_id)
        if not src:
            warnings.append(
                {
                    "type": "unknown_source_id",
                    "section": "experience",
                    "value": grp.source_id,
                    "message": f"Experience ID '{grp.source_id}' does not exist in Master Profile.",
                }
            )
            continue
        src_text = " ".join(src.bullets) + f" {src.dates} {src.company} {src.role}"
        src_nums = _extract_numbers(src_text)
        for b in grp.bullets:
            b_nums = _extract_numbers(b)
            invented = b_nums - src_nums
            if invented:
                warnings.append(
                    {
                        "type": "unverified_metric",
                        "section": f"experience.{grp.source_id}",
                        "value": ", ".join(sorted(invented)),
                        "message": f"Number(s) {sorted(invented)} in tailored bullet not found in original '{src.role} @ {src.company}'.",
                    }
                )
        exp_diffs.append(
            {
                "id": grp.source_id,
                "label": f"{src.role} @ {src.company}",
                "original_bullets": src.bullets,
                "tailored_bullets": grp.bullets,
            }
        )

    # 3. Verify project entries & metrics
    proj_diffs = []
    for grp in tailored.selected_projects:
        src = proj_map.get(grp.source_id)
        if not src:
            warnings.append(
                {
                    "type": "unknown_source_id",
                    "section": "projects",
                    "value": grp.source_id,
                    "message": f"Project ID '{grp.source_id}' does not exist in Master Profile.",
                }
            )
            continue
        src_text = " ".join(src.bullets) + f" {src.dates} {src.title} {' '.join(src.tech_stack)}"
        src_nums = _extract_numbers(src_text)
        for b in grp.bullets:
            b_nums = _extract_numbers(b)
            invented = b_nums - src_nums
            if invented:
                warnings.append(
                    {
                        "type": "unverified_metric",
                        "section": f"projects.{grp.source_id}",
                        "value": ", ".join(sorted(invented)),
                        "message": f"Number(s) {sorted(invented)} in tailored bullet not found in original project '{src.title}'.",
                    }
                )
        proj_diffs.append(
            {
                "id": grp.source_id,
                "label": src.title,
                "original_bullets": src.bullets,
                "tailored_bullets": grp.bullets,
            }
        )

    # 4. Verify certifications & achievements
    cert_set = {c.strip().lower() for c in profile.certifications}
    for c in tailored.selected_certifications:
        if c.strip().lower() not in cert_set:
            warnings.append(
                {
                    "type": "unverified_certification",
                    "section": "certifications",
                    "value": c,
                    "message": f"Certification '{c}' is not in your Master Profile.",
                }
            )

    ach_set = {a.strip().lower() for a in profile.achievements}
    for a in tailored.selected_achievements:
        if a.strip().lower() not in ach_set:
            warnings.append(
                {
                    "type": "unverified_achievement",
                    "section": "achievements",
                    "value": a,
                    "message": f"Achievement '{a}' is not in your Master Profile.",
                }
            )

    is_ok = len(warnings) == 0
    diff_json = {
        "original_headline": profile.headline,
        "tailored_headline": tailored.headline,
        "original_summary": profile.summary,
        "tailored_summary": tailored.summary,
        "experience": exp_diffs,
        "projects": proj_diffs,
        "tailoring_rationale": tailored.tailoring_rationale,
    }
    return is_ok, warnings, diff_json


def tailor_resume_with_gemini(
    profile: MasterProfileData,
    job_title: str,
    company: str,
    jd_raw: str,
    model: str | None = None,
) -> TailoredResumeOutput:
    gemini = GeminiService()
    system_instruction = (
        "You are an ethical, ATS-focused resume editor. "
        "STRICT RULES — ZERO EXCEPTIONS:\n"
        "1. NEVER fabricate, exaggerate, or invent skills, tools, metrics, percentages, dates, degrees, companies, projects, or certifications.\n"
        "2. Select ONLY skills present in the Master Profile (you may reorder them to prioritize JD relevance).\n"
        "3. Every entry in selected_experience and selected_projects MUST use an exact source_id from the Master Profile.\n"
        "4. You may lightly tighten/rephrase bullets for clarity and keyword alignment using ONLY facts already in that entry's original bullets.\n"
        "5. Keep every number/percentage identical to the original bullet. Never introduce new numbers.\n"
        "6. Copy selected_certifications and selected_achievements verbatim from the Master Profile."
    )
    prompt = (
        f"TARGET JOB:\nRole: {job_title}\nCompany: {company}\n\n"
        f"JOB DESCRIPTION:\n{(jd_raw or '')[:12000]}\n\n"
        f"VERIFIED MASTER PROFILE (SINGLE SOURCE OF TRUTH):\n{profile.model_dump_json(indent=2)}\n\n"
        "Produce a clean, single-page tailored resume selection following all strict non-fabrication rules."
    )
    raw_tailored = gemini.generate_structured(
        prompt=prompt,
        schema=_GeminiTailoredResumeSchema,
        model=model,
        system_instruction=system_instruction,
        temperature=0.1,
    )
    return TailoredResumeOutput(
        headline=raw_tailored.headline,
        summary=raw_tailored.summary,
        selected_skills=raw_tailored.selected_skills.model_dump(),
        selected_experience=raw_tailored.selected_experience,
        selected_projects=raw_tailored.selected_projects,
        selected_certifications=raw_tailored.selected_certifications,
        selected_achievements=raw_tailored.selected_achievements,
        tailoring_rationale=raw_tailored.tailoring_rationale,
    )


def render_resume_html(profile: MasterProfileData, tailored: TailoredResumeOutput) -> str:
    exp_map = {e.id: e for e in profile.experience}
    proj_map = {p.id: p for p in profile.projects}

    exp_blocks = []
    for grp in tailored.selected_experience:
        src = exp_map.get(grp.source_id)
        if src:
            exp_blocks.append(
                {
                    "role": src.role,
                    "company": src.company,
                    "location": src.location,
                    "dates": src.dates,
                    "bullets": grp.bullets or src.bullets,
                }
            )

    proj_blocks = []
    for grp in tailored.selected_projects:
        src = proj_map.get(grp.source_id)
        if src:
            proj_blocks.append(
                {
                    "title": src.title,
                    "tech_stack": ", ".join(src.tech_stack),
                    "dates": src.dates,
                    "link": src.link,
                    "bullets": grp.bullets or src.bullets,
                }
            )

    non_empty_skills = [
        (cat.replace("_", " ").title().replace("Ai Ml", "AI / ML"), items)
        for cat, items in (tailored.selected_skills or profile.skills).items()
        if items
    ]

    tpl = _jinja.get_template("resume_ats.html")
    return tpl.render(
        contact=profile.contact,
        headline=tailored.headline or profile.headline,
        summary=tailored.summary or profile.summary,
        skills=non_empty_skills,
        experience=exp_blocks,
        projects=proj_blocks,
        education=profile.education,
        certifications=tailored.selected_certifications,
        achievements=tailored.selected_achievements,
    )


def render_pdf_from_html_sync(html: str, out_path: Path) -> Path:
    """Renders ATS-friendly A4 PDF using Playwright Chromium (sync API, safe in worker thread)."""
    from playwright.sync_api import sync_playwright

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        try:
            page = browser.new_page()
            page.set_content(html, wait_until="load")
            page.pdf(
                path=str(out_path),
                format="A4",
                print_background=True,
                margin={"top": "12mm", "right": "12mm", "bottom": "12mm", "left": "12mm"},
            )
        finally:
            browser.close()
    return out_path


def build_pdf_filename(company: str, role: str, job_id: int) -> str:
    safe_comp = re.sub(r"[^a-zA-Z0-9]+", "_", company).strip("_")[:24] or "Company"
    safe_role = re.sub(r"[^a-zA-Z0-9]+", "_", role).strip("_")[:28] or "Role"
    return f"Resume_{safe_comp}_{safe_role}_job{job_id}.pdf"


def get_pdf_output_path(filename: str) -> Path:
    return RESUMES_DIR / filename
