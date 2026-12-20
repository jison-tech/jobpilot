from __future__ import annotations

import json

from app.schemas.job import JobAnalysisResult
from app.schemas.profile import MasterProfileData
from app.services.gemini_client import GeminiService


def analyze_job_against_profile(
    title: str,
    company: str,
    location: str,
    jd_raw: str,
    profile: MasterProfileData,
    grad_year: int = 2027,
    max_yoe: int = 1,
    model: str | None = None,
) -> JobAnalysisResult:
    gemini = GeminiService()
    system_instruction = (
        "You are a career coach and technical recruiter evaluating a job description against a "
        "candidate's VERIFIED master profile. Be realistic, accurate, and conservative. "
        "Never assume the candidate has skills not listed in their profile. "
        f"Candidate is a {grad_year} graduate / fresher (max {max_yoe} YOE). "
        "Target roles: AI Engineer, ML Engineer, Python Developer, Frontend Developer (and entry-level Software Engineer). "
        "Target locations: Chennai, Bengaluru/Bangalore, Coimbatore, or Remote India."
    )

    profile_summary = {
        "education": [e.model_dump() for e in profile.education],
        "skills": profile.skills,
        "projects": [{"title": p.title, "tech_stack": p.tech_stack, "bullets": p.bullets} for p in profile.projects],
        "experience": [{"role": x.role, "company": x.company, "dates": x.dates, "bullets": x.bullets} for x in profile.experience],
        "certifications": profile.certifications,
    }

    prompt = (
        f"JOB:\nTitle: {title}\nCompany: {company}\nLocation: {location}\n\n"
        f"JOB DESCRIPTION:\n{(jd_raw or 'No JD text provided — assess from title & location only.')[:14000]}\n\n"
        f"CANDIDATE MASTER PROFILE:\n{json.dumps(profile_summary, indent=2)}\n\n"
        "Return a structured fit analysis with match_score (0-100), eligibility_status, "
        "matched_skills, missing_skills, experience_gap, red_flags, recommended_action, and a concise summary."
    )
    return gemini.generate_structured(
        prompt=prompt,
        schema=JobAnalysisResult,
        model=model,
        system_instruction=system_instruction,
        temperature=0.1,
    )
