from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.db.models import AppSetting, CompanySource, DiscoveryRun, Job, StatusHistory
from app.services.dedup import (
    canonicalize_url,
    compute_fingerprint,
    compute_jd_hash,
    extract_ats_job_id,
    find_duplicate,
)
from app.services.discovery.ashby import fetch_ashby
from app.services.discovery.base import DiscoveredJobDTO
from app.services.discovery.email_alerts import fetch_email_job_alerts
from app.services.discovery.greenhouse import fetch_greenhouse
from app.services.discovery.lever import fetch_lever
from app.services.discovery.rss_feeds import fetch_remotive_jobs
from app.services.discovery.smartrecruiters import fetch_smartrecruiters
from app.services.discovery.workable import fetch_workable
from app.services.filtering import evaluate_hard_filters
from app.services.policy import detect_ats_type, get_policy_mode


def get_runtime_filter_settings(db: Session) -> dict:
    def _get(key: str, default):
        row = db.query(AppSetting).filter(AppSetting.key == key).first()
        if not row:
            return default
        try:
            return json.loads(row.value_json)
        except json.JSONDecodeError:
            return default

    return {
        "target_cities": _get("target_cities", ["Chennai", "Bengaluru", "Bangalore", "Coimbatore"]),
        "allow_remote_india": bool(_get("allow_remote_india", True)),
        "max_yoe": int(_get("max_yoe", 1)),
        "grad_year": int(_get("grad_year", 2027)),
        "min_shortlist_score": int(_get("min_shortlist_score", 65)),
    }


async def fetch_for_source(source: CompanySource) -> list[DiscoveredJobDTO]:
    ats = source.ats_type.lower()
    if ats == "greenhouse":
        return await fetch_greenhouse(source.company_name, source.board_slug)
    if ats == "lever":
        return await fetch_lever(source.company_name, source.board_slug)
    if ats == "ashby":
        return await fetch_ashby(source.company_name, source.board_slug)
    if ats == "smartrecruiters":
        return await fetch_smartrecruiters(source.company_name, source.board_slug)
    if ats == "workable":
        return await fetch_workable(source.company_name, source.board_slug)
    if ats == "remotive":
        return await fetch_remotive_jobs()
    return []


def ingest_discovered_jobs(
    db: Session,
    items: list[DiscoveredJobDTO],
    filter_settings: dict,
    bypass_filters: bool = False,
) -> tuple[int, int, int, list[Job]]:
    """Returns (duplicates_skipped, filtered_out, new_saved, created_jobs)."""
    dups = 0
    filtered = 0
    created: list[Job] = []

    for dto in items:
        if not dto.url or not dto.title:
            continue
        canon = canonicalize_url(dto.url)
        ats = dto.ats_type if dto.ats_type != "unknown" else detect_ats_type(canon)
        ats_job_id = dto.ats_job_id or extract_ats_job_id(canon, ats)
        policy_mode = get_policy_mode(canon)

        # Strictly exclude all restricted portals from discovery & pipeline
        if policy_mode == "manual_only":
            filtered += 1
            continue

        dup = find_duplicate(
            db,
            canonical_url=canon,
            company=dto.company,
            title=dto.title,
            location=dto.location,
            ats_type=ats,
            ats_job_id=ats_job_id,
        )
        if dup:
            dups += 1
            continue

        flt = evaluate_hard_filters(
            title=dto.title,
            location=dto.location,
            jd_text=dto.jd_raw,
            target_cities=filter_settings["target_cities"],
            allow_remote_india=filter_settings["allow_remote_india"],
            max_yoe=filter_settings["max_yoe"],
            grad_year=filter_settings["grad_year"],
        )
        if not flt.passed and not bypass_filters:
            filtered += 1
            continue

        job = Job(
            canonical_url=canon,
            apply_url=dto.apply_url or canon,
            ats_type=ats,
            ats_job_id=ats_job_id,
            fingerprint_hash=compute_fingerprint(dto.company, dto.title, dto.location),
            policy_mode=policy_mode,
            title=dto.title[:300],
            company=dto.company[:200],
            location=dto.location[:300],
            work_mode=flt.work_mode,
            source_name=dto.source_name[:100],
            department=dto.department[:200],
            jd_raw=dto.jd_raw,
            jd_hash=compute_jd_hash(dto.jd_raw),
            role_category=flt.role_category or ("Other" if bypass_filters else ""),
            eligibility_status=flt.eligibility_status if flt.passed else "borderline",
            eligibility_notes=flt.reason if not bypass_filters else f"Manual import ({flt.reason})",
            status="discovered",
        )
        db.add(job)
        db.flush()
        db.add(StatusHistory(job_id=job.id, from_status="", to_status="discovered", reason=f"Discovered via {dto.source_name}"))
        created.append(job)

    db.commit()
    return dups, filtered, len(created), created


async def run_discovery(db: Session, include_remotive: bool = True, include_email_alerts: bool = False) -> DiscoveryRun:
    run = DiscoveryRun(started_at=datetime.now(timezone.utc))
    db.add(run)
    db.commit()

    filter_settings = get_runtime_filter_settings(db)
    sources = db.query(CompanySource).filter(CompanySource.enabled.is_(True)).all()
    errors: list[str] = []
    all_items: list[DiscoveredJobDTO] = []

    for src in sources:
        run.sources_checked += 1
        try:
            jobs = await fetch_for_source(src)
            src.last_synced_at = datetime.now(timezone.utc)
            src.last_job_count = len(jobs)
            src.last_error = ""
            all_items.extend(jobs)
        except Exception as exc:
            err = f"{src.company_name} ({src.ats_type}:{src.board_slug}): {exc}"
            src.last_error = str(exc)[:500]
            src.last_synced_at = datetime.now(timezone.utc)
            errors.append(err)
        db.commit()
        # Polite pause between sources
        await asyncio.sleep(0.4)

    if include_remotive:
        try:
            remotive_jobs = await fetch_remotive_jobs()
            all_items.extend(remotive_jobs)
        except Exception as exc:
            errors.append(f"Remotive API: {exc}")

    if include_email_alerts:
        try:
            email_jobs = await asyncio.to_thread(fetch_email_job_alerts)
            all_items.extend(email_jobs)
        except Exception as exc:
            errors.append(f"Email alerts IMAP: {exc}")

    dups, filtered, saved, _ = ingest_discovered_jobs(db, all_items, filter_settings)
    run.raw_found = len(all_items)
    run.duplicates_skipped = dups
    run.filtered_out = filtered
    run.new_saved = saved
    run.errors_json = json.dumps(errors)
    run.finished_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(run)
    return run
