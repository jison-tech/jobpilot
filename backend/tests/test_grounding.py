from app.schemas.profile import MasterProfileData, ProjectEntry
from app.schemas.resume import TailoredBulletGroup, TailoredResumeOutput
from app.services.tailor import verify_grounding


def _sample_profile() -> MasterProfileData:
    return MasterProfileData(
        skills={"languages": ["Python", "TypeScript"], "ai_ml": ["PyTorch"], "frontend": ["React"]},
        projects=[
            ProjectEntry(
                id="proj_1",
                title="RAG Study Assistant",
                tech_stack=["Python", "FastAPI", "React"],
                dates="2026",
                bullets=["Built a document QA app achieving 40% faster retrieval across 500 PDFs."],
            )
        ],
        certifications=["AWS Cloud Practitioner"],
        achievements=["Top 5 Hackathon Finalist"],
    )


def test_grounding_passes_when_facts_match():
    profile = _sample_profile()
    tailored = TailoredResumeOutput(
        selected_skills={"languages": ["Python"], "frontend": ["React"]},
        selected_projects=[
            TailoredBulletGroup(
                source_id="proj_1",
                bullets=["Engineered a QA app delivering 40% faster retrieval over 500 PDFs."],
            )
        ],
        selected_certifications=["AWS Cloud Practitioner"],
        selected_achievements=["Top 5 Hackathon Finalist"],
    )
    ok, warnings, _diff = verify_grounding(profile, tailored)
    assert ok is True
    assert warnings == []


def test_grounding_catches_fabricated_skill_metric_and_id():
    profile = _sample_profile()
    tailored = TailoredResumeOutput(
        selected_skills={"ai_ml": ["PyTorch", "Kubernetes"]},
        selected_projects=[
            TailoredBulletGroup(
                source_id="proj_1",
                bullets=["Improved retrieval speed by 85% across 10000 PDFs."],
            ),
            TailoredBulletGroup(
                source_id="proj_fake",
                bullets=["Fake project bullet."],
            ),
        ],
        selected_certifications=["Google ML Engineer"],
    )
    ok, warnings, _diff = verify_grounding(profile, tailored)
    assert ok is False
    types = {w["type"] for w in warnings}
    assert "unverified_skill" in types
    assert "unverified_metric" in types
    assert "unknown_source_id" in types
    assert "unverified_certification" in types
