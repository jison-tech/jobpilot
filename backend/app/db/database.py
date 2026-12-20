from __future__ import annotations

import json
from collections.abc import Generator

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import SEED_COMPANIES_PATH, settings


class Base(DeclarativeBase):
    pass


def _build_engine():
    connect_args = {"check_same_thread": False} if settings.DATABASE_URL.startswith("sqlite") else {}
    eng = create_engine(settings.DATABASE_URL, connect_args=connect_args, future=True)

    if settings.DATABASE_URL.startswith("sqlite"):
        @event.listens_for(eng, "connect")
        def _set_sqlite_pragma(dbapi_conn, _connection_record):
            cursor = dbapi_conn.cursor()
            cursor.execute("PRAGMA journal_mode=WAL;")
            cursor.execute("PRAGMA foreign_keys=ON;")
            cursor.execute("PRAGMA busy_timeout=5000;")
            cursor.close()

    return eng


engine = _build_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    from app.db import models  # noqa: F401

    Base.metadata.create_all(bind=engine)
    _seed_initial_data()


def _seed_initial_data() -> None:
    from app.db.models import AppSetting, CompanySource

    with SessionLocal() as db:
        if db.query(CompanySource).count() == 0 and SEED_COMPANIES_PATH.exists():
            data = json.loads(SEED_COMPANIES_PATH.read_text(encoding="utf-8"))
            for item in data:
                db.add(
                    CompanySource(
                        company_name=item["company_name"],
                        ats_type=item["ats_type"],
                        board_slug=item["board_slug"],
                        careers_url=item.get("careers_url", ""),
                        enabled=bool(item.get("enabled", True)),
                    )
                )
            db.commit()

        defaults = {
            "target_cities": settings.TARGET_CITIES,
            "target_roles": settings.TARGET_ROLES,
            "grad_year": settings.GRAD_YEAR,
            "max_yoe": settings.MAX_YOE,
            "allow_remote_india": settings.ALLOW_REMOTE_INDIA,
            "min_shortlist_score": settings.MIN_SHORTLIST_SCORE,
            "gemini_model_fast": settings.GEMINI_MODEL_FAST,
            "gemini_model_tailor": settings.GEMINI_MODEL_TAILOR,
            "sheet_backend": settings.SHEET_BACKEND,
        }
        for key, value in defaults.items():
            if db.query(AppSetting).filter(AppSetting.key == key).first() is None:
                db.add(AppSetting(key=key, value_json=json.dumps(value)))
        db.commit()
