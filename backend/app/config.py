from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[1]  # backend/
ROOT_DIR = BASE_DIR.parent  # project root
DATA_DIR = BASE_DIR / "data"
RESUMES_DIR = DATA_DIR / "resumes"
SCREENSHOTS_DIR = DATA_DIR / "screenshots"
BROWSER_PROFILE_DIR = DATA_DIR / "browser_profile"
SEED_COMPANIES_PATH = DATA_DIR / "seed_companies.json"

for _d in (DATA_DIR, RESUMES_DIR, SCREENSHOTS_DIR, BROWSER_PROFILE_DIR):
    _d.mkdir(parents=True, exist_ok=True)


class Settings(BaseSettings):
    """Runtime configuration loaded from root .env.local (with backend/.env fallback)."""

    model_config = SettingsConfigDict(
        env_file=(
            str(ROOT_DIR / ".env.local"),
            str(ROOT_DIR / ".env"),
            str(BASE_DIR / ".env.local"),
            str(BASE_DIR / ".env"),
        ),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "AI Job Application Automation Agent"
    DATABASE_URL: str = f"sqlite:///{(DATA_DIR / 'job_agent.db').as_posix()}"

    # Gemini
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL_FAST: str = "gemini-3.5-flash-lite"
    GEMINI_MODEL_TAILOR: str = "gemini-3.5-flash-lite"

    # Candidate / targeting defaults
    GRAD_YEAR: int = 2027
    MAX_YOE: int = 1
    ALLOW_REMOTE_INDIA: bool = True
    MIN_SHORTLIST_SCORE: int = 65
    TARGET_CITIES: list[str] = Field(
        default_factory=lambda: ["Chennai", "Bengaluru", "Bangalore", "Coimbatore"]
    )
    TARGET_ROLES: list[str] = Field(
        default_factory=lambda: [
            "AI Engineer",
            "Machine Learning Engineer",
            "ML Engineer",
            "Python Developer",
            "Frontend Developer",
            "Software Engineer",
        ]
    )

    # Google Sheets
    SHEET_BACKEND: Literal["disabled", "apps_script", "gspread"] = "disabled"
    SHEET_WEBHOOK_URL: str = ""
    SHEET_WEBHOOK_SECRET: str = ""
    GOOGLE_SERVICE_ACCOUNT_JSON: str = ""
    GOOGLE_SHEET_ID: str = ""

    # Playwright
    PLAYWRIGHT_HEADLESS: bool = False
    DRAFT_SESSION_TTL_MINUTES: int = 20

    # Optional IMAP email alert reader
    IMAP_HOST: str = "imap.gmail.com"
    IMAP_USER: str = ""
    IMAP_APP_PASSWORD: str = ""

    # CORS origins for local React dashboard
    CORS_ORIGINS: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:3000",
            "http://127.0.0.1:3000",
        ]
    )


settings = Settings()
