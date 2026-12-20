# AGENTS.md — JobPilot AI

Project instructions for AI coding agents working in `Automatic Job Apply/`.

## Overview
**JobPilot AI** is a local, human-in-the-loop AI Job Application Automation Agent targeting **2027 graduates / freshers (0–1 YOE)** for **AI Engineer, ML Engineer, Python Developer, and Frontend Developer** roles in **Chennai, Bengaluru, and Coimbatore** (+ India-compatible Remote).

## Mandatory Skill Routing
Always read and follow the matching global skill (`~/.gemini/config/skills/<name>/SKILL.md`) before starting work:

| Task Type | Required Skill |
| --- | --- |
| Ambiguous requirements, new feature discovery, edge cases | **`spec`** |
| Technical design, architecture, file-by-file breakdown | **`plan`** |
| Implementing an approved plan or feature slice | **`build`** |
| Bug investigation, failing builds, runtime errors, TDD | **`tdd-debug`** |
| Python 3.13, FastAPI, Pydantic v2, SQLAlchemy 2.0, Gemini API | **`python-fastapi`** |
| React 18, TypeScript, Vite, Tailwind CSS UI | **`react-tailwind`** |
| Playwright browser automation, embedded iframes, PDF rendering | **`playwright-automation`** |
| Secret leaks, approval gates, input safety, external skill/MCP audits | **`code-security-review`** |

## Hard Git Restriction
- **DO NOT run any Git commands** (`git init`, `git status`, `git add`, `git commit`, `git push`, `git pull`, `git branch`, `git checkout`, `git merge`, `git rebase`, `git reset`, etc.) unless the user **explicitly asks** you to run them in the current turn.
- Provide suggested Git commands as text when helpful instead of executing them.

### Branch & Commit Convention (Reference)
- `main`: production releases only (initial setup & packages -> merged PRs from `develop`)
- `develop`: integration branch
- `feat/*` / `fix/*` / `chore/*`: branched from `develop`, merged via Pull Request
- Use **Conventional Commits** (`feat(scope): ...`, `fix(scope): ...`, `chore: ...`, `docs: ...`).
- Never commit secrets or local runtime data (`.env.local`, `backend/data/*.db*`, `backend/data/resumes/*`, `backend/data/screenshots/*`, `backend/data/browser_profile/`, `backend/data/logs/`, `.github/modernize/`, `node_modules/`, `frontend/dist/`).

## Tech Stack
- **Backend:** Python 3.13, FastAPI, Uvicorn, Pydantic v2 (`pydantic-settings`), SQLAlchemy 2.0, SQLite (WAL mode)
- **AI / LLM:** `google-genai` SDK (default: `gemini-3.5-flash-lite`)
- **Automation & PDF:** Playwright (`sync_api` in dedicated worker thread), `pypdf`, `python-docx`, Jinja2
- **Frontend:** React 18, TypeScript, Vite 6, Tailwind CSS 3, `lucide-react`
- **Tracking:** Private Google Sheet + Apps Script Web App webhook (`backend/scripts/sheets_webhook.gs`)

## Project Structure
```text
Automatic Job Apply/
├── .editorconfig
├── .env.example
├── .env.local                         # Local secrets (git-ignored)
├── .github/
│   ├── PULL_REQUEST_TEMPLATE.md
│   └── workflows/ci.yml               # Backend syntax + Ruff lint + frontend build
├── .gitignore
├── AGENTS.md                          # Agent rules & skill routing (this file)
├── LICENSE                            # MIT License
├── PROJECT_OVERVIEW.md                # Extended architecture & design notes
├── README.md                          # GitHub-facing documentation
├── start.bat                          # Windows Command Prompt launcher
├── start.ps1                          # Windows PowerShell launcher
├── backend/
│   ├── pyproject.toml                 # Ruff & pytest configuration
│   ├── requirements.txt
│   ├── data/
│   │   └── seed_companies.json        # 13 verified live ATS boards
│   ├── scripts/
│   │   └── sheets_webhook.gs          # Private Google Sheet Apps Script webhook
│   ├── app/
│   │   ├── main.py                    # FastAPI entry point, middleware, error handler
│   │   ├── config.py                  # Pydantic settings loader (.env.local)
│   │   ├── logging_config.py          # Rotating file + console logging
│   │   ├── db/
│   │   │   ├── database.py            # SQLite WAL engine & seed init
│   │   │   └── models.py              # SQLAlchemy 2.0 ORM models
│   │   ├── schemas/
│   │   │   ├── application.py
│   │   │   ├── job.py
│   │   │   ├── profile.py
│   │   │   └── resume.py
│   │   ├── api/
│   │   │   ├── applications.py        # Draft prepare, edit, approve-and-submit
│   │   │   ├── autopilot.py           # Autopilot run & recurring schedule API
│   │   │   ├── jobs.py                # Pipeline CRUD, URL import, Gemini analyze
│   │   │   ├── profile.py             # Master profile & resume upload parser
│   │   │   ├── resumes.py             # Grounded resume generation & diff API
│   │   │   ├── settings.py            # Runtime preferences & Gemini ping
│   │   │   ├── sources.py             # ATS board watchlist & discovery runs
│   │   │   └── sync.py                # Google Sheets outbox status & flush
│   │   ├── templates/
│   │   │   └── resume_ats.html        # Single-column A4 ATS PDF template
│   │   └── services/
│   │       ├── analyzer.py            # JD vs MasterProfile fit & skill-gap scorer
│   │       ├── autopilot.py           # End-to-end automated pipeline & scheduler
│   │       ├── dedup.py               # URL canonicalization & fuzzy deduplication
│   │       ├── filtering.py           # Role, city, 2027/YOE & remote region filters
│   │       ├── gemini_client.py       # google-genai structured output wrapper
│   │       ├── policy.py              # Domain policy & restricted portal blocker
│   │       ├── resume_parser.py       # PDF/DOCX/TXT/MD -> MasterProfile parser
│   │       ├── sheets_sync.py         # Apps Script / gspread sync + SQLite outbox
│   │       ├── tailor.py              # Grounded tailor + verifier + PDF renderer
│   │       ├── discovery/
│   │       │   ├── ashby.py
│   │       │   ├── base.py
│   │       │   ├── email_alerts.py    # Optional ATS-only IMAP digest parser
│   │       │   ├── greenhouse.py
│   │       │   ├── lever.py
│   │       │   ├── rss_feeds.py       # Remotive public API
│   │       │   ├── runner.py          # Orchestrates discovery -> policy -> dedup -> filter
│   │       │   ├── smartrecruiters.py # Scoped to country=in
│   │       │   ├── url_importer.py
│   │       │   └── workable.py
│   │       └── browser/
│   │           ├── captcha_detector.py
│   │           ├── session_manager.py # Windows-safe worker thread & iframe detection
│   │           ├── submitter.py       # Single-use constant-time approval token gate
│   │           └── adapters/
│   │               ├── ashby.py
│   │               ├── base.py
│   │               ├── generic.py
│   │               ├── greenhouse.py
│   │               └── lever.py
│   └── tests/                         # Existing unit & API tests (do not add new unless asked)
└── frontend/
    ├── index.html
    ├── package.json
    ├── package-lock.json
    ├── postcss.config.js
    ├── tailwind.config.js
    ├── tsconfig.json
    ├── vite.config.ts
    └── src/
        ├── App.tsx
        ├── index.css
        ├── main.tsx                   # Wraps <App /> in <ErrorBoundary>
        ├── api/client.ts
        ├── types/index.ts
        ├── components/
        │   ├── AddJobModal.tsx
        │   ├── ErrorBoundary.tsx
        │   ├── JobDrawer.tsx
        │   ├── Layout.tsx
        │   ├── ResumeDiffViewer.tsx
        │   └── StatusBadge.tsx
        └── pages/
            ├── ApprovalQueuePage.tsx
            ├── OverviewPage.tsx
            ├── PipelinePage.tsx
            ├── ProfilePage.tsx
            ├── SettingsPage.tsx
            └── SourcesPage.tsx
```

## Exact Commands
- **Start app (Windows CMD):** `start.bat`
- **Start app (PowerShell):** `powershell -ExecutionPolicy Bypass -File .\start.ps1`
- **Backend lint:** `ruff check backend/app --config backend/pyproject.toml`
- **Backend syntax check:** `python -m compileall -q backend/app`
- **Frontend build / typecheck:** `npm --prefix frontend run build`

## Hard Safety & Compliance Rules
1. **Never fabricate resume facts.** Tailored resumes must only reference verified `MasterProfile` IDs and pass `verify_grounding()` before auto-attaching.
2. **Never bypass human approval.** Final application submission requires an explicit dashboard confirmation issuing a single-use constant-time verified `approval_token` in `backend/app/services/browser/submitter.py`.
3. **Never bypass CAPTCHAs, Turnstile, logins, or 2FA.** Detect them and pause the draft as `needs_manual_action`.
4. **Exclude restricted portals.** Keep `linkedin.com`, `naukri.com`, `indeed.*`, `internshala.com`, `wellfound.com`, `glassdoor.*`, etc. blocked in `policy.py`, `discovery/runner.py`, `discovery/email_alerts.py`, and `/api/jobs/import-url`.
5. **Keep Google Sheets private.** Write via secret-protected Apps Script webhook (not anonymous public links).

## Known Technical Gotchas
- **Gemini structured output:** Never use `dict[str, ...]` in Pydantic schemas sent to `response_schema` (`additionalProperties` is rejected by the Gemini API). Use explicit nested `BaseModel` fields.
- **Deprecated Gemini models:** Avoid `gemini-2.5-flash` (404 for new keys); default is `gemini-3.5-flash-lite`.
- **Playwright on Windows Python 3.13:** Run `playwright.sync_api` inside the dedicated worker thread (`session_manager.py`) — never directly on FastAPI's asyncio event loop.
- **Embedded ATS iframes:** Greenhouse forms (e.g., Databricks, Stripe, Rubrik) often render inside `job-boards.greenhouse.io/embed/job_app` iframes and hydrate after ~3 seconds. Always use `_find_form_frame()` and `domcontentloaded` (not `networkidle`).
- **Windows CMD launcher:** Use `start "..." /D "%~dp0..."` instead of nested quotes inside `cmd /k` to handle spaces in `Automatic Job Apply`.
