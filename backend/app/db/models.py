from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class AppSetting(Base):
    __tablename__ = "app_settings"

    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    value_json: Mapped[str] = mapped_column(Text, default="{}")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class CompanySource(Base):
    __tablename__ = "company_sources"
    __table_args__ = (UniqueConstraint("ats_type", "board_slug", name="uq_source_ats_slug"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    company_name: Mapped[str] = mapped_column(String(200), nullable=False)
    ats_type: Mapped[str] = mapped_column(String(50), nullable=False)  # greenhouse|lever|ashby|smartrecruiters|workable|rss
    board_slug: Mapped[str] = mapped_column(String(200), nullable=False)
    careers_url: Mapped[str] = mapped_column(String(500), default="")
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_job_count: Mapped[int] = mapped_column(Integer, default=0)
    last_error: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class MasterProfile(Base):
    __tablename__ = "master_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    version: Mapped[int] = mapped_column(Integer, default=1, unique=True)
    profile_json: Mapped[str] = mapped_column(Text, nullable=False)
    raw_resume_text: Mapped[str] = mapped_column(Text, default="")
    source_filename: Mapped[str] = mapped_column(String(255), default="")
    source_file_path: Mapped[str] = mapped_column(String(500), default="")
    is_verified_by_user: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class Job(Base):
    __tablename__ = "jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    canonical_url: Mapped[str] = mapped_column(String(1000), unique=True, nullable=False)
    apply_url: Mapped[str] = mapped_column(String(1000), default="")
    ats_type: Mapped[str] = mapped_column(String(50), default="unknown")
    ats_job_id: Mapped[str] = mapped_column(String(200), default="", index=True)
    fingerprint_hash: Mapped[str] = mapped_column(String(64), default="", index=True)
    policy_mode: Mapped[str] = mapped_column(String(30), default="form_fill_allowed")  # api_supported|form_fill_allowed|manual_only

    title: Mapped[str] = mapped_column(String(300), nullable=False)
    company: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    location: Mapped[str] = mapped_column(String(300), default="")
    work_mode: Mapped[str] = mapped_column(String(50), default="onsite")  # onsite|hybrid|remote|unknown
    source_name: Mapped[str] = mapped_column(String(100), default="manual")
    department: Mapped[str] = mapped_column(String(200), default="")

    jd_raw: Mapped[str] = mapped_column(Text, default="")
    jd_hash: Mapped[str] = mapped_column(String(64), default="")

    role_category: Mapped[str] = mapped_column(String(100), default="")
    eligibility_status: Mapped[str] = mapped_column(String(30), default="pending")  # pending|eligible|borderline|ineligible
    eligibility_notes: Mapped[str] = mapped_column(Text, default="")
    match_score: Mapped[float | None] = mapped_column(Float, nullable=True, index=True)
    analysis_json: Mapped[str] = mapped_column(Text, default="")

    # discovered | shortlisted | applying | applied | rejected | interview | archived
    status: Mapped[str] = mapped_column(String(30), default="discovered", index=True)
    notes: Mapped[str] = mapped_column(Text, default="")
    discovered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    applied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    resumes: Mapped[list["ResumeVariant"]] = relationship(
        back_populates="job", cascade="all, delete-orphan", order_by="desc(ResumeVariant.created_at)"
    )
    drafts: Mapped[list["ApplicationDraft"]] = relationship(
        back_populates="job", cascade="all, delete-orphan", order_by="desc(ApplicationDraft.created_at)"
    )


class ResumeVariant(Base):
    __tablename__ = "resume_variants"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), index=True)
    profile_version: Mapped[int] = mapped_column(Integer, default=1)
    tailored_json: Mapped[str] = mapped_column(Text, nullable=False)
    diff_json: Mapped[str] = mapped_column(Text, default="{}")
    grounding_warnings_json: Mapped[str] = mapped_column(Text, default="[]")
    is_grounded_ok: Mapped[bool] = mapped_column(Boolean, default=True)
    pdf_path: Mapped[str] = mapped_column(String(500), default="")
    pdf_filename: Mapped[str] = mapped_column(String(255), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    job: Mapped["Job"] = relationship(back_populates="resumes")


class ApplicationDraft(Base):
    __tablename__ = "application_drafts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), index=True)
    resume_variant_id: Mapped[int | None] = mapped_column(
        ForeignKey("resume_variants.id", ondelete="SET NULL"), nullable=True
    )
    # preparing | awaiting_approval | approved | submitting | submitted | needs_manual_action | failed | discarded
    status: Mapped[str] = mapped_column(String(40), default="preparing", index=True)
    form_url: Mapped[str] = mapped_column(String(1000), default="")
    ats_type: Mapped[str] = mapped_column(String(50), default="unknown")

    form_fields_json: Mapped[str] = mapped_column(Text, default="[]")
    uncertain_fields_json: Mapped[str] = mapped_column(Text, default="[]")
    screenshot_path: Mapped[str] = mapped_column(String(500), default="")
    confirmation_screenshot_path: Mapped[str] = mapped_column(String(500), default="")

    # Hard approval gate fields
    approval_token: Mapped[str | None] = mapped_column(String(128), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    error_message: Mapped[str] = mapped_column(Text, default="")
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    job: Mapped["Job"] = relationship(back_populates="drafts")
    resume_variant: Mapped["ResumeVariant | None"] = relationship()


class StatusHistory(Base):
    __tablename__ = "status_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), index=True)
    from_status: Mapped[str] = mapped_column(String(30), default="")
    to_status: Mapped[str] = mapped_column(String(30), nullable=False)
    reason: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class SheetSyncQueue(Base):
    __tablename__ = "sheet_sync_queue"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), index=True)
    payload_json: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="pending", index=True)  # pending|synced|failed
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    last_error: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class DiscoveryRun(Base):
    __tablename__ = "discovery_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    sources_checked: Mapped[int] = mapped_column(Integer, default=0)
    raw_found: Mapped[int] = mapped_column(Integer, default=0)
    duplicates_skipped: Mapped[int] = mapped_column(Integer, default=0)
    filtered_out: Mapped[int] = mapped_column(Integer, default=0)
    new_saved: Mapped[int] = mapped_column(Integer, default=0)
    errors_json: Mapped[str] = mapped_column(Text, default="[]")
