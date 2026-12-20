from __future__ import annotations

from pydantic import BaseModel, Field


class TailoredBulletGroup(BaseModel):
    source_id: str
    bullets: list[str] = Field(default_factory=list)


class TailoredResumeOutput(BaseModel):
    """Structured Gemini output referencing ONLY verified MasterProfile IDs."""

    headline: str = ""
    summary: str = ""
    selected_skills: dict[str, list[str]] = Field(default_factory=dict)
    selected_experience: list[TailoredBulletGroup] = Field(default_factory=list)
    selected_projects: list[TailoredBulletGroup] = Field(default_factory=list)
    selected_certifications: list[str] = Field(default_factory=list)
    selected_achievements: list[str] = Field(default_factory=list)
    tailoring_rationale: str = ""


class GenerateResumeRequest(BaseModel):
    use_pro_model: bool = False
