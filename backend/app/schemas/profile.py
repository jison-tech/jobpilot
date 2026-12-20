from __future__ import annotations

from pydantic import BaseModel, Field


class ContactInfo(BaseModel):
    full_name: str = ""
    email: str = ""
    phone: str = ""
    location: str = "Chennai, India"
    linkedin_url: str = ""
    github_url: str = ""
    portfolio_url: str = ""


class EducationEntry(BaseModel):
    id: str
    degree: str = ""
    branch: str = ""
    institution: str = ""
    location: str = ""
    start_year: str = ""
    grad_year: str = "2027"
    cgpa_or_score: str = ""


class ProjectEntry(BaseModel):
    id: str
    title: str = ""
    tech_stack: list[str] = Field(default_factory=list)
    dates: str = ""
    link: str = ""
    bullets: list[str] = Field(default_factory=list)


class ExperienceEntry(BaseModel):
    id: str
    role: str = ""
    company: str = ""
    location: str = ""
    dates: str = ""
    bullets: list[str] = Field(default_factory=list)


class CommonAnswers(BaseModel):
    work_authorization: str = "Authorized to work in India without sponsorship"
    requires_sponsorship: bool = False
    willing_to_relocate: bool = True
    preferred_locations: str = "Chennai, Bengaluru, Coimbatore"
    notice_period: str = "Immediate / 2027 Graduate"
    expected_ctc: str = ""
    current_ctc: str = "0 (Fresher)"
    gender: str = ""
    availability: str = "2027 Graduate / Available for Full-Time & Internship"


class MasterProfileData(BaseModel):
    contact: ContactInfo = Field(default_factory=ContactInfo)
    headline: str = ""
    summary: str = ""
    education: list[EducationEntry] = Field(default_factory=list)
    skills: dict[str, list[str]] = Field(
        default_factory=lambda: {
            "languages": [],
            "ai_ml": [],
            "backend": [],
            "frontend": [],
            "tools_cloud": [],
        }
    )
    projects: list[ProjectEntry] = Field(default_factory=list)
    experience: list[ExperienceEntry] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)
    achievements: list[str] = Field(default_factory=list)
    common_answers: CommonAnswers = Field(default_factory=CommonAnswers)


class MasterProfileUpdate(BaseModel):
    profile: MasterProfileData
    is_verified_by_user: bool = False
