from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

JobStatus = Literal[
    "discovered",
    "shortlisted",
    "applying",
    "applied",
    "rejected",
    "interview",
    "archived",
]


class JobAnalysisResult(BaseModel):
    match_score: int = Field(ge=0, le=100)
    role_category: str = ""  # AI Engineer | ML Engineer | Python Developer | Frontend Developer | Other
    eligibility_status: Literal["eligible", "borderline", "ineligible"] = "borderline"
    eligibility_reason: str = ""
    matched_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    experience_gap: str = ""
    red_flags: list[str] = Field(default_factory=list)
    recommended_action: Literal["shortlist", "review", "skip"] = "review"
    summary: str = ""


class JobImportRequest(BaseModel):
    url: str
    title: str | None = None
    company: str | None = None
    location: str | None = None
    jd_text: str | None = None


class JobStatusUpdate(BaseModel):
    status: JobStatus
    notes: str | None = None
    reason: str | None = None


class JobNotesUpdate(BaseModel):
    notes: str


class BulkStatusUpdate(BaseModel):
    job_ids: list[int]
    status: JobStatus
