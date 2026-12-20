from __future__ import annotations

from io import BytesIO
from pathlib import Path

from docx import Document
from pypdf import PdfReader

from pydantic import BaseModel, Field

from app.schemas.profile import (
    CommonAnswers,
    ContactInfo,
    EducationEntry,
    ExperienceEntry,
    MasterProfileData,
    ProjectEntry,
)
from app.services.gemini_client import GeminiService


class _SkillsBuckets(BaseModel):
    languages: list[str] = Field(default_factory=list)
    ai_ml: list[str] = Field(default_factory=list)
    backend: list[str] = Field(default_factory=list)
    frontend: list[str] = Field(default_factory=list)
    tools_cloud: list[str] = Field(default_factory=list)


class _GeminiMasterProfileSchema(BaseModel):
    """Gemini-compatible schema (no dict/additionalProperties fields)."""

    contact: ContactInfo = Field(default_factory=ContactInfo)
    headline: str = ""
    summary: str = ""
    education: list[EducationEntry] = Field(default_factory=list)
    skills: _SkillsBuckets = Field(default_factory=_SkillsBuckets)
    projects: list[ProjectEntry] = Field(default_factory=list)
    experience: list[ExperienceEntry] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)
    achievements: list[str] = Field(default_factory=list)
    common_answers: CommonAnswers = Field(default_factory=CommonAnswers)


def extract_text_from_resume_bytes(filename: str, data: bytes) -> str:
    ext = Path(filename).suffix.lower()
    if ext == ".pdf":
        reader = PdfReader(BytesIO(data))
        pages = [p.extract_text() or "" for p in reader.pages]
        return "\n".join(pages).strip()
    if ext in (".docx", ".doc"):
        doc = Document(BytesIO(data))
        lines = [p.text for p in doc.paragraphs if p.text.strip()]
        for table in doc.tables:
            for row in table.rows:
                row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                if row_text:
                    lines.append(row_text)
        return "\n".join(lines).strip()
    return data.decode("utf-8", errors="ignore").strip()


def parse_resume_to_profile(raw_text: str, model: str | None = None) -> MasterProfileData:
    if not raw_text.strip():
        raise ValueError("Uploaded resume appears to contain no extractable text.")

    gemini = GeminiService()
    system_instruction = (
        "You are a strict resume parser. Extract ONLY facts explicitly written in the resume text. "
        "NEVER invent skills, metrics, dates, companies, projects, certifications, or URLs. "
        "Assign short unique IDs like 'edu_1', 'proj_1', 'proj_2', 'exp_1'. "
        "Group skills under keys: languages, ai_ml, backend, frontend, tools_cloud. "
        "If a field is missing in the resume, leave it empty."
    )
    prompt = f"Parse the following resume into the structured JSON schema:\n\n{raw_text[:20000]}"
    raw_parsed = gemini.generate_structured(
        prompt=prompt,
        schema=_GeminiMasterProfileSchema,
        model=model,
        system_instruction=system_instruction,
        temperature=0.0,
    )
    parsed = MasterProfileData(
        contact=raw_parsed.contact,
        headline=raw_parsed.headline,
        summary=raw_parsed.summary,
        education=raw_parsed.education,
        skills=raw_parsed.skills.model_dump(),
        projects=raw_parsed.projects,
        experience=raw_parsed.experience,
        certifications=raw_parsed.certifications,
        achievements=raw_parsed.achievements,
        common_answers=raw_parsed.common_answers,
    )
    # Ensure every entry has a stable ID
    for i, e in enumerate(parsed.education, 1):
        if not e.id:
            e.id = f"edu_{i}"
    for i, p in enumerate(parsed.projects, 1):
        if not p.id:
            p.id = f"proj_{i}"
    for i, x in enumerate(parsed.experience, 1):
        if not x.id:
            x.id = f"exp_{i}"
    return parsed
